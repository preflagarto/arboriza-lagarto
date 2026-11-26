from django.core.management.base import BaseCommand

from participacao.models import Notificacao, StatusEmail
from participacao.tasks import enviar_email_notificacao


class Command(BaseCommand):
    help = "Recoloca na fila e-mails pendentes ou com falha, inclusive após indisponibilidade do broker."

    def handle(self, *args, **options):
        pendentes = Notificacao.objects.filter(
            status_envio_email__in=[StatusEmail.PENDENTE, StatusEmail.FALHA]
        )
        total = 0
        for pk in pendentes.order_by("pk").values_list("pk", flat=True).iterator():
            enviar_email_notificacao.delay(pk)
            total += 1
        self.stdout.write(f"Notificações encaminhadas: {total}.")
