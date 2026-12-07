import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.urls import reverse

from identidade.models import Perfil, Usuario
from identidade.primeiro_admin import CHAVE_CONVITE, resumo


class Command(BaseCommand):
    help = "Emite um código de 15 minutos para cadastrar o primeiro administrador pelo navegador."

    def handle(self, *args, **options):
        if Usuario.objects.filter(perfil=Perfil.ADMINISTRADOR).exists():
            raise CommandError("Já existe um administrador.")
        codigo = secrets.token_urlsafe(24)
        cache.set(CHAVE_CONVITE, resumo(codigo), timeout=900)
        self.stdout.write(
            settings.PUBLIC_BASE_URL.rstrip("/") + reverse("primeiro-administrador")
        )
        self.stdout.write(f"Código de instalação (15 minutos): {codigo}")
