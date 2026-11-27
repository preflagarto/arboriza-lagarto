from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from identidade.models import Usuario
from identidade.permissoes import servidor_responsavel

from .models import (
    Denuncia,
    Notificacao,
    StatusDenuncia,
    StatusEmail,
    TramitacaoDenuncia,
)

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
