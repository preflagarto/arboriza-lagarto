from celery import shared_task
from django.db.models import F

from .models import Arvore


@shared_task
def consolidar_acesso(arvore_id: int) -> None:
    Arvore.objects.filter(pk=arvore_id).update(
        contador_acessos=F("contador_acessos") + 1
    )
