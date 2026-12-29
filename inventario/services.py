import logging
from datetime import date
from uuid import UUID

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import connection, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils.crypto import salted_hmac

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from catalogos.models import Bairro, Especie
from comum.imagens import descricao_da_foto, webp
from identidade.models import Usuario
from identidade.permissoes import servidor_responsavel

from .models import Acao, Arvore, Estado, FotoArvore, FotoIntervencao, Intervencao


@transaction.atomic
def registrar_intervencao(
    *,
    autor: Usuario,
    arvore_uuid: UUID,
    tipo_acao: str,
    data_intervencao: date,
    parecer_tecnico: str,
    estado_resultante: str,
    fotos: tuple[UploadedFile, ...] = (),
    descricoes: tuple[str, ...] = (),
) -> Intervencao:
    servidor = servidor_responsavel(autor)
    arvore = Arvore.objects.select_for_update().get(uuid=arvore_uuid)
    if arvore.estado_fitossanitario == Estado.SUPRIMIDA:
        raise ValidationError("A árvore já foi suprimida.")
    if (tipo_acao == Acao.SUPRESSAO) != (estado_resultante == Estado.SUPRIMIDA):
        raise ValidationError(
            {"estado_resultante": "A supressão deve resultar no estado Suprimida."}
        )
    intervencao = Intervencao(
        arvore=arvore,
        servidor=servidor,
        tipo_acao=tipo_acao,
        data_intervencao=data_intervencao,
        parecer_tecnico=parecer_tecnico.strip(),
        estado_anterior=arvore.estado_fitossanitario,
        estado_resultante=estado_resultante,
    )
    intervencao.full_clean()
    intervencao.save()
    for indice, arquivo in enumerate(fotos):
        dados = webp(arquivo)
        foto = FotoIntervencao(
            intervencao=intervencao,
            conteudo=dados,
            tamanho_bytes=len(dados),
            texto_alternativo=descricao_da_foto(
                descricoes,
                indice,
                f"{intervencao.get_tipo_acao_display()} na árvore "
                f"{arvore.codigo_identificador}",
            ),
        )
        foto.url_arquivo = reverse("foto-intervencao", args=[foto.uuid])
        foto.save()
    arvore.estado_fitossanitario = estado_resultante
    arvore.save(update_fields=["estado_fitossanitario", "atualizado_em"])
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.REGISTRO_INTERVENCAO,
        entidade="ARVORE",
        registro=str(arvore.uuid),
        antes={"estado": intervencao.estado_anterior},
        depois={
            "estado": estado_resultante,
            "tipo_acao": tipo_acao,
            "intervencao": str(intervencao.uuid),
            "data_intervencao": data_intervencao.isoformat(),
        },
    )
    return intervencao


def identificacao_municipal() -> tuple[int, str]:
    # Reservar a chave no próprio PostgreSQL também funciona sob concorrência.
    with connection.cursor() as cursor:
        while True:
            cursor.execute(
                "SELECT nextval(pg_get_serial_sequence(%s, 'id'))",
                [Arvore._meta.db_table],
            )
            pk = cursor.fetchone()[0]
            codigo = f"LAG-{pk:06d}"
            if not Arvore.objects.filter(
                Q(pk=pk) | Q(codigo_identificador=codigo)
            ).exists():
                return pk, codigo


def atribuir_rotas_qr(arvore: Arvore) -> None:
    arvore.qr_code_svg_url = reverse("qr-arvore", args=[arvore.uuid, "svg"])
    arvore.qr_code_png_url = reverse("qr-arvore", args=[arvore.uuid, "png"])


def descrever_fotos(arvore: Arvore, textos: dict[UUID, str]) -> int:
    """Atualiza o texto alternativo das fotos ativas que mudaram."""
    alteradas = 0
    fotos = FotoArvore.objects.defer("conteudo").filter(
        arvore=arvore, ativa=True, uuid__in=textos
    )
    for foto in fotos:
        texto = descricao_da_foto((textos[foto.uuid],), 0, foto.texto_alternativo)
        if texto != foto.texto_alternativo:
            foto.texto_alternativo = texto
            foto.save(update_fields=["texto_alternativo"])
            alteradas += 1
    return alteradas


@transaction.atomic
def gravar_arvore(
    *,
    autor: Usuario,
    dados: dict,
    uuid: UUID | None = None,
    fotos: tuple[UploadedFile, ...] = (),
    substituir: UUID | None = None,
    descricoes: tuple[str, ...] = (),
    textos_fotos: dict[UUID, str] | None = None,
) -> Arvore:
    servidor = servidor_responsavel(autor)
    if uuid:
        arvore = Arvore.objects.select_for_update().get(uuid=uuid)
    else:
        pk, codigo = identificacao_municipal()
        arvore = Arvore(id=pk, codigo_identificador=codigo, servidor_cadastro=servidor)
        arvore.slug_url = str(arvore.uuid)
    antes = {}
    for campo, valor in dados.items():
        if campo in ("especie", "bairro"):
            modelo = Especie if campo == "especie" else Bairro
            if uuid:
                antes[campo] = str(getattr(arvore, campo).uuid)
            selecionado = modelo.objects.filter(uuid=valor, ativo=True).first()
            if selecionado is None:
                raise ValidationError({campo: "Selecione um registro ativo."})
            setattr(arvore, campo, selecionado)
        elif campo in (
            "latitude",
            "longitude",
            "porte_estimado",
            "estado_fitossanitario",
            "endereco_referencia",
            "observacoes",
        ):
            if (
                not uuid
                and campo == "estado_fitossanitario"
                and valor == Estado.SUPRIMIDA
            ):
                raise ValidationError(
                    {campo: "Registre a supressão pelas intervenções."}
                )
            anterior = getattr(arvore, campo)
            if uuid:
                antes[campo] = str(anterior)
            if (
                uuid
                and campo == "estado_fitossanitario"
                and anterior != valor
                and Estado.SUPRIMIDA in (anterior, valor)
            ):
                raise ValidationError(
                    {
                        campo: "Registre a supressão pelas intervenções. O histórico de uma árvore suprimida é permanente."
                    }
                )
            setattr(arvore, campo, valor)
        else:
            raise ValidationError("Campo de árvore inválido.")
    anterior_foto = None
    if substituir:
        anterior_foto = FotoArvore.objects.filter(
            arvore_id=arvore.pk, ativa=True, uuid=substituir
        ).first()
        if not anterior_foto or not fotos:
            raise ValidationError(
                "Para substituir, envie a nova foto e selecione uma foto ativa da árvore."
            )
    tem_foto = bool(
        uuid and FotoArvore.objects.filter(arvore=arvore, ativa=True).exists()
    )
    if not tem_foto and not fotos:
        raise ValidationError("O exemplar precisa de ao menos uma foto.")
    atribuir_rotas_qr(arvore)
    arvore.full_clean()
    arvore.save(force_insert=not uuid)
    if anterior_foto:
        anterior_foto.ativa = False
        anterior_foto.save(update_fields=["ativa"])
    principal = not FotoArvore.objects.filter(
        arvore=arvore, ativa=True, principal=True
    ).exists()
    textos_alterados = descrever_fotos(arvore, textos_fotos or {})
    for indice, arquivo in enumerate(fotos):
        conteudo = webp(arquivo)
        foto = FotoArvore(
            arvore=arvore,
            servidor_upload=servidor,
            conteudo=conteudo,
            tamanho_bytes=len(conteudo),
            texto_alternativo=descricao_da_foto(
                descricoes,
                indice,
                f"{arvore.especie.nome_popular}, árvore {arvore.codigo_identificador}, "
                f"em {arvore.endereco_referencia}",
            ),
            principal=principal,
        )
        foto.url_arquivo = reverse("foto-arvore", args=[foto.uuid])
        foto.save()
        principal = False
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.EDICAO_ARVORE if uuid else AcaoAuditoria.CADASTRO_ARVORE,
        entidade="ARVORE",
        registro=str(arvore.uuid),
        antes=antes if uuid else None,
        depois={
            **{k: str(v) for k, v in dados.items()},
            "fotos_adicionadas": len(fotos),
            "foto_substituida": str(substituir) if substituir else None,
            "descricoes_alteradas": textos_alterados,
        },
    )
    return arvore


def contar_visita(arvore: Arvore, visitante: str) -> None:
    chave = salted_hmac("visita-arvore", f"{arvore.uuid}:{visitante}").hexdigest()
    from redis.exceptions import RedisError

    from .tasks import consolidar_acesso

    try:
        nova_visita = cache.add("visita:" + chave, True, timeout=1800)
    except RedisError:
        logging.getLogger(__name__).warning(
            "Cache de visitas indisponível.", exc_info=True
        )
        return
    if nova_visita:
        transaction.on_commit(lambda: consolidar_acesso.delay(arvore.pk), robust=True)
