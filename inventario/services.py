from datetime import date
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from identidade.models import Usuario
from identidade.permissoes import servidor_responsavel

from .models import Acao, Arvore, Estado, Intervencao


@transaction.atomic
def registrar_intervencao(
    *,
    autor: Usuario,
    arvore_uuid: UUID,
    tipo_acao: str,
    data_intervencao: date,
    parecer_tecnico: str,
    estado_resultante: str,
) -> Intervencao:
    servidor = servidor_responsavel(autor)
    arvore = Arvore.objects.select_for_update().get(uuid=arvore_uuid)
    if arvore.estado_fitossanitario == Estado.SUPRIMIDA:
        raise ValidationError("A árvore já foi suprimida.")
    if (tipo_acao == Acao.SUPRESSAO) != (estado_resultante == Estado.SUPRIMIDA):
        raise ValidationError("A supressão deve resultar no estado Suprimida.")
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
