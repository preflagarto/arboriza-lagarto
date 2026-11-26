import hashlib
import hmac

from cryptography.fernet import Fernet
from django.conf import settings
from django.db import models


def indice(dominio: str, valor: str) -> str:
    return hmac.new(
        settings.INDICE_KEY.encode(), f"{dominio}:{valor}".encode(), hashlib.sha256
    ).hexdigest()


class TextoProtegido(models.TextField):
    """Armazena texto autenticado e criptografado. Buscas exatas usam os índices HMAC."""

    def get_prep_value(self, value):
        valor = super().get_prep_value(value)
        if valor is None:
            return None
        return Fernet(settings.DADOS_KEY).encrypt(valor.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        return Fernet(settings.DADOS_KEY).decrypt(value.encode()).decode()
