from datetime import datetime
from decimal import Decimal
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.core.mail import send_mail
from django.db import connection, transaction
from django.utils import timezone

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from catalogos.models import Bairro, CategoriaDenuncia
from comum.imagens import descricao_da_foto, webp
from identidade.models import Cidadao, Perfil, Usuario
from identidade.permissoes import servidor_responsavel
from inventario.models import Arvore

from .models import (
    Comentario,
    ConfiguracaoComentarios,
    Denuncia,
    FotoDenuncia,
    Notificacao,
    OrigemFoto,
    StatusDenuncia,
    StatusEmail,
    TramitacaoDenuncia,
)
from .selectors import configuracao_comentarios

PROXIMOS_STATUS: dict[str, set[str]] = {
    StatusDenuncia.ABERTA: {StatusDenuncia.EM_ANALISE},
    StatusDenuncia.EM_ANALISE: {
        StatusDenuncia.VISTORIA_AGENDADA,
        StatusDenuncia.CONCLUIDA,
        StatusDenuncia.IMPROCEDENTE,
    },
    StatusDenuncia.VISTORIA_AGENDADA: {
        StatusDenuncia.CONCLUIDA,
        StatusDenuncia.IMPROCEDENTE,
    },
}


@transaction.atomic
def tramitar_denuncia(
    *,
    autor: Usuario,
    denuncia_uuid: UUID,
    status_novo: str,
    parecer_tecnico: str,
    observacoes_vistoria: str = "",
    fotos: tuple[UploadedFile, ...] = (),
    descricoes: tuple[str, ...] = (),
) -> TramitacaoDenuncia:
    from .tasks import enviar_email_notificacao

    servidor = servidor_responsavel(autor)
    denuncia = Denuncia.objects.select_for_update().get(uuid=denuncia_uuid)
    destinos = PROXIMOS_STATUS.get(denuncia.status)
    # Um parecer também pode ser emitido sem alterar uma etapa em andamento (RF39).
    if destinos is None or (
        status_novo != denuncia.status and status_novo not in destinos
    ):
        raise ValidationError("Tramitação incompatível com o estado atual da denúncia.")
    evento = TramitacaoDenuncia(
        denuncia=denuncia,
        servidor=servidor,
        status_anterior=denuncia.status,
        status_novo=status_novo,
        parecer_tecnico=parecer_tecnico.strip(),
        observacoes_vistoria=observacoes_vistoria,
    )
    evento.full_clean()
    evento.save()
    anexar_fotos(denuncia, fotos, evento, descricoes)
    denuncia.status = status_novo
    if status_novo in (StatusDenuncia.CONCLUIDA, StatusDenuncia.IMPROCEDENTE):
        denuncia.parecer_final = evento.parecer_tecnico
    denuncia.save(update_fields=["status", "parecer_final", "atualizado_em"])
    aviso = Notificacao.objects.create(
        denuncia=denuncia,
        cidadao_id=denuncia.cidadao_id,
        tramitacao=evento,
        titulo=f"Atualização da denúncia {denuncia.protocolo}",
        mensagem=f"{denuncia.get_status_display()}. {evento.parecer_tecnico}",
    )
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.TRAMITACAO_DENUNCIA,
        entidade="DENUNCIA",
        registro=str(denuncia.uuid),
        antes={"status": evento.status_anterior},
        depois={"status": status_novo, "tramitacao": str(evento.uuid)},
    )
    transaction.on_commit(lambda: enviar_email_notificacao.delay(aviso.pk), robust=True)
    return evento


@transaction.atomic
def enviar_notificacao(notificacao_id: int) -> None:
    """Serializa reenvios da mesma notificação e preserva a tramitação original."""
    aviso = (
        Notificacao.objects.select_for_update(of=("self",))
        .select_related("cidadao__usuario")
        .get(pk=notificacao_id)
    )
    if aviso.status_envio_email == StatusEmail.ENVIADO:
        return
    try:
        quantidade = send_mail(
            aviso.titulo, aviso.mensagem, None, [aviso.cidadao.usuario.email]
        )
        if not quantidade:
            raise OSError("O servidor de e-mail não aceitou a mensagem.")
    except OSError:
        aviso.status_envio_email = StatusEmail.FALHA
        aviso.save(update_fields=["status_envio_email"])
        return
    aviso.status_envio_email = StatusEmail.ENVIADO
    aviso.enviada_email_em = timezone.now()
    aviso.save(update_fields=["status_envio_email", "enviada_email_em"])


def cidadao_responsavel(autor: Usuario) -> Cidadao:
    conta = (
        Usuario.objects.select_for_update(of=("self",))
        .select_related("cidadao")
        .filter(pk=autor.pk, is_active=True, perfil=Perfil.PUBLICO)
        .first()
    )
    if conta is None or conta.cidadao is None:
        raise PermissionDenied("A operação exige uma conta de cidadão ativa.")
    return conta.cidadao


@transaction.atomic
def comentar(*, autor: Usuario, arvore_uuid: UUID, texto: str) -> Comentario:
    cidadao = cidadao_responsavel(autor)
    politica = configuracao_comentarios()
    if not politica.publicacao_ativa:
        raise ValidationError("O envio de novos comentários está desativado.")
    arvore = Arvore.objects.get(uuid=arvore_uuid)
    comentario = Comentario(
        arvore=arvore,
        cidadao=cidadao,
        texto=texto.strip(),
        pendente_moderacao=politica.moderacao_previa,
    )
    comentario.full_clean()
    comentario.save()
    return comentario


@transaction.atomic
def alterar_comentario(*, autor: Usuario, uuid: UUID, texto: str | None) -> None:
    cidadao = cidadao_responsavel(autor)
    item = Comentario.objects.select_for_update().get(
        uuid=uuid, cidadao=cidadao, excluido_pelo_autor=False
    )
    if texto is None:
        item.excluido_pelo_autor = True
    elif texto.strip() != item.texto:
        item.texto = texto.strip()
        if not item.oculto and configuracao_comentarios().moderacao_previa:
            item.pendente_moderacao = True
            item.administrador_moderacao = None
            item.moderado_em = None
    item.full_clean()
    item.save(
        update_fields=[
            "texto",
            "excluido_pelo_autor",
            "pendente_moderacao",
            "administrador_moderacao",
            "moderado_em",
            "atualizado_em",
        ]
    )


@transaction.atomic
def moderar_comentario(
    *,
    autor: Usuario,
    uuid: UUID,
    motivo: str | None,
    versao: datetime | None = None,
) -> None:
    servidor = servidor_responsavel(autor, administrador=True)
    item = Comentario.objects.select_for_update().get(uuid=uuid)
    if versao is not None and item.atualizado_em != versao:
        raise ValidationError(
            "O comentário mudou. Confira o texto atual antes de moderar."
        )
    if item.oculto or item.excluido_pelo_autor:
        raise ValidationError("O comentário está oculto ou foi excluído pelo autor.")
    if motivo is None and not item.pendente_moderacao:
        raise ValidationError("O comentário já está publicado.")
    anterior = {"oculto": False, "pendente_moderacao": item.pendente_moderacao}
    item.oculto = motivo is not None
    item.motivo_moderacao = motivo.strip() if motivo is not None else ""
    item.pendente_moderacao = False
    item.administrador_moderacao, item.moderado_em = servidor, timezone.now()
    item.full_clean()
    item.save()
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.MODERACAO_COMENTARIO,
        entidade="COMENTARIO",
        registro=str(uuid),
        antes=anterior,
        depois={
            "oculto": item.oculto,
            "pendente_moderacao": False,
            "motivo": item.motivo_moderacao,
        },
    )


@transaction.atomic
def configurar_comentarios(
    *, autor: Usuario, publicacao_ativa: bool, moderacao_previa: bool
) -> ConfiguracaoComentarios:
    servidor = servidor_responsavel(autor, administrador=True)
    politica, _ = ConfiguracaoComentarios.objects.select_for_update().get_or_create(
        pk=1
    )
    anterior = {
        "publicacao_ativa": politica.publicacao_ativa,
        "moderacao_previa": politica.moderacao_previa,
    }
    novos = {"publicacao_ativa": publicacao_ativa, "moderacao_previa": moderacao_previa}
    if anterior != novos:
        politica.publicacao_ativa = publicacao_ativa
        politica.moderacao_previa = moderacao_previa
        politica.save(update_fields=[*novos, "atualizado_em"])
        registrar_acao(
            servidor=servidor,
            acao=AcaoAuditoria.GESTAO_PARAMETRO,
            entidade="CONFIGURACAO_COMENTARIOS",
            registro=str(politica.uuid),
            antes=anterior,
            depois=novos,
        )
    return politica


def anexar_fotos(
    denuncia: Denuncia,
    fotos: tuple[UploadedFile, ...],
    evento: TramitacaoDenuncia | None = None,
    descricoes: tuple[str, ...] = (),
) -> None:
    for indice, arquivo in enumerate(fotos):
        dados = webp(arquivo)
        foto = FotoDenuncia(
            denuncia=denuncia,
            tramitacao=evento,
            conteudo=dados,
            tamanho_bytes=len(dados),
            origem=OrigemFoto.PROVIDENCIA_TECNICA
            if evento
            else OrigemFoto.EVIDENCIA_CIDADAO,
            texto_alternativo=descricao_da_foto(
                descricoes, indice, f"Fotografia da denúncia {denuncia.protocolo}"
            ),
        )
        foto.url_arquivo = f"{foto.uuid}.webp"
        foto.save()


@transaction.atomic
def abrir_denuncia(
    *,
    autor: Usuario,
    categoria: UUID,
    descricao: str,
    arvore: UUID | None = None,
    bairro: UUID | None = None,
    latitude: Decimal | None = None,
    longitude: Decimal | None = None,
    endereco_referencia: str = "",
    fotos: tuple[UploadedFile, ...] = (),
    descricoes: tuple[str, ...] = (),
) -> Denuncia:
    cidadao = cidadao_responsavel(autor)
    classe = CategoriaDenuncia.objects.filter(uuid=categoria, ativo=True).first()
    if classe is None:
        raise ValidationError({"categoria": "Selecione uma categoria ativa."})
    local: Bairro | None
    exemplar = None
    if arvore:
        exemplar = Arvore.objects.select_related("bairro").filter(uuid=arvore).first()
        if exemplar is None or latitude is not None or longitude is not None:
            raise ValidationError(
                "Selecione uma árvore cadastrada ou informe um ponto no mapa."
            )
        local = exemplar.bairro
    else:
        if bairro is None or latitude is None or longitude is None:
            faltantes = {
                "bairro": (bairro, "Selecione o bairro."),
                "latitude": (latitude, "Marque o ponto no mapa ou informe a latitude."),
                "longitude": (
                    longitude,
                    "Marque o ponto no mapa ou informe a longitude.",
                ),
            }
            raise ValidationError(
                {
                    campo: texto
                    for campo, (valor, texto) in faltantes.items()
                    if valor is None
                }
            )
        local = Bairro.objects.filter(uuid=bairro, ativo=True).first()
        if local is None:
            raise ValidationError({"bairro": "Selecione um bairro ativo."})
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT nextval(pg_get_serial_sequence(%s, 'id'))",
            [Denuncia._meta.db_table],
        )
        pk = cursor.fetchone()[0]
    denuncia = Denuncia(
        id=pk,
        protocolo=f"D{pk:010d}",
        cidadao=cidadao,
        categoria=classe,
        arvore=exemplar,
        bairro=local,
        latitude=latitude,
        longitude=longitude,
        descricao=descricao.strip(),
        endereco_referencia=endereco_referencia,
    )
    denuncia.full_clean()
    denuncia.save(force_insert=True)
    anexar_fotos(denuncia, fotos, descricoes=descricoes)
    return denuncia
