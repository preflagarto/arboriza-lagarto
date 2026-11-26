from celery import shared_task

from .services import enviar_notificacao


@shared_task
def enviar_email_notificacao(notificacao_id: int) -> None:
    enviar_notificacao(notificacao_id)
