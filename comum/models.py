import uuid

from django.db import models


class RegistroPublico(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        abstract = True


class RegistroDatado(RegistroPublico):
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Foto(RegistroPublico):
    conteudo = models.BinaryField(null=True, editable=False)
    url_arquivo = models.CharField(max_length=500)
    tamanho_bytes = models.PositiveIntegerField()
    texto_alternativo = models.CharField(max_length=255)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tamanho_bytes__gt=0),
                name="%(class)s_tamanho_positivo",
            )
        ]
