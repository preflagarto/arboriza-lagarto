from decimal import Decimal
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from catalogos.models import Bairro, Especie
from identidade.models import Usuario
from identidade.permissoes import servidor_responsavel
from inventario.models import Arvore, FotoArvore

from .formato import PHOTOS
from .models import FichaLegada, FotoLegada, Situacao
from .origem import FichaOrigem


@transaction.atomic
def importar_ficha(origem: FichaOrigem) -> str:
    ficha, criada = FichaLegada.objects.select_for_update().get_or_create(
        id_origem=origem.dados["id"],
        defaults={"dados": origem.dados, "inventario": origem.inventario},
    )
    existentes = {
        foto.tipo: foto for foto in ficha.fotos.only("tipo", "caminho", "sha256")
    }
    alterada = ficha.dados != origem.dados or ficha.inventario != origem.inventario
    revisada = ficha.situacao != Situacao.PENDENTE
    for tipo in PHOTOS:
        anterior = existentes.get(tipo)
        nova = origem.fotos.get(tipo)
        if nova is None:
            # Uma cópia com um arquivo faltante não apaga os bytes já recuperados.
            if anterior and origem.dados.get(tipo) != anterior.caminho:
                alterada = True
                if not revisada:
                    anterior.delete()
        elif anterior is None or (anterior.caminho, anterior.sha256) != (
            nova.caminho,
            nova.sha256,
        ):
            alterada = True
            if not revisada:
                FotoLegada.objects.update_or_create(
                    ficha=ficha,
                    tipo=tipo,
                    defaults={
                        "caminho": nova.caminho,
                        "sha256": nova.sha256,
                        "formato": nova.formato,
                        "conteudo": nova.conteudo,
                        "miniatura": nova.miniatura,
                    },
                )
    if revisada and alterada:
        return "divergente após revisão"
    if alterada and not criada:
        ficha.dados, ficha.inventario = origem.dados, origem.inventario
        ficha.save(update_fields=["dados", "inventario"])
    if criada:
        return "importada"
    return "atualizada" if alterada else "inalterada"


def _identificacao_municipal() -> tuple[int, str]:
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


@transaction.atomic
def revisar_ficha(
    *,
    ficha_uuid: UUID,
    autor: Usuario,
    situacao: str,
    especie: UUID,
    bairro: UUID | None = None,
    endereco_referencia: str = "",
    latitude: Decimal | None = None,
    longitude: Decimal | None = None,
    porte_estimado: str = "",
    estado_fitossanitario: str = "",
    foto_confirmada: str = "",
    foto_sha256: str = "",
) -> FichaLegada:
    revisor = servidor_responsavel(autor)
    ficha = FichaLegada.objects.select_for_update().get(uuid=ficha_uuid)
    if ficha.situacao != Situacao.PENDENTE:
        raise ValidationError("Esta ficha já foi revisada.")
    especie_confirmada = Especie.objects.filter(uuid=especie, ativo=True).first()
    if especie_confirmada is None:
        raise ValidationError({"especie": "Selecione uma espécie ativa."})
    if situacao == Situacao.PUBLICADA:
        if bairro is None or latitude is None or longitude is None:
            raise ValidationError(
                "Informe o bairro, a latitude e a longitude do exemplar."
            )
        localidade = Bairro.objects.filter(uuid=bairro, ativo=True).first()
        if localidade is None:
            raise ValidationError({"bairro": "Selecione um bairro ativo."})
        fotos = list(ficha.fotos.defer("miniatura"))
        if not any(
            foto.tipo == foto_confirmada and foto.sha256 == foto_sha256
            for foto in fotos
        ):
            raise ValidationError(
                {"foto_confirmada": "Confirme uma fotografia disponível desta ficha."}
            )
        pk, codigo = _identificacao_municipal()
        uuid_publico = uuid4()
        arvore = Arvore(
            id=pk,
            codigo_identificador=codigo,
            uuid=uuid_publico,
            slug_url=str(uuid_publico),
            especie=especie_confirmada,
            bairro=localidade,
            endereco_referencia=endereco_referencia.strip(),
            latitude=latitude,
            longitude=longitude,
            porte_estimado=porte_estimado,
            estado_fitossanitario=estado_fitossanitario,
            servidor_cadastro=revisor,
        )
        arvore.full_clean()
        try:
            with transaction.atomic():
                arvore.save(force_insert=True)
        except IntegrityError as erro:
            diagnostico = getattr(erro.__cause__, "diag", None)
            if (
                getattr(diagnostico, "constraint_name", None)
                == "arvore_coordenadas_unicas"
            ):
                raise ValidationError(
                    "Já existe um exemplar nestas coordenadas."
                ) from erro
            raise
        for foto in fotos:
            FotoArvore.objects.create(
                arvore=arvore,
                servidor_upload=revisor,
                formato=foto.formato,
                principal=foto.tipo == foto_confirmada,
                tamanho_bytes=len(foto.conteudo),
                texto_alternativo=f"{PHOTOS[foto.tipo]} de {especie_confirmada.nome_popular}"[
                    :255
                ],
                url_arquivo=reverse("foto-legada", args=[foto.uuid]),
            )
        registrar_acao(
            servidor=revisor,
            acao=AcaoAuditoria.CADASTRO_ARVORE,
            entidade="ARVORE",
            registro=str(arvore.uuid),
            antes=None,
            depois={
                "codigo": codigo,
                "ficha_legada": str(ficha.uuid),
                "especie": str(especie),
                "bairro": str(bairro),
                "estado": estado_fitossanitario,
                "latitude": str(latitude),
                "longitude": str(longitude),
            },
        )
        ficha.arvore = arvore
    elif situacao != Situacao.ESPECIE:
        raise ValidationError(
            "Confirme se a ficha descreve uma espécie ou um exemplar."
        )
    ficha.revisor, ficha.especie = revisor, especie_confirmada
    ficha.revisada_em, ficha.situacao = timezone.now(), situacao
    ficha.save(
        update_fields=["revisor", "especie", "revisada_em", "situacao", "arvore"]
    )
    registrar_acao(
        servidor=revisor,
        acao=AcaoAuditoria.REVISAO_LEGADO,
        entidade="FICHA_LEGADA",
        registro=str(ficha.uuid),
        antes={"situacao": Situacao.PENDENTE},
        depois={
            "situacao": situacao,
            "id_origem": ficha.id_origem,
            "especie": str(especie),
            "arvore": str(ficha.arvore.uuid) if ficha.arvore else None,
            "foto_confirmada": foto_confirmada if ficha.arvore else None,
            "foto_sha256": foto_sha256 if ficha.arvore else None,
        },
    )
    return ficha
