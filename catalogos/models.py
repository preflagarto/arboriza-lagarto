from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from comum.models import RegistroDatado


class Localidade(models.TextChoices):
    BAIRRO = "BAIRRO", "Bairro"
    POVOADO = "POVOADO", "Povoado"
    ZONA_RURAL = "ZONA_RURAL", "Zona rural"


class Bairro(RegistroDatado):
    def __str__(self) -> str:
        return self.nome

    nome = models.CharField(max_length=100, unique=True)
    tipo_localidade = models.CharField(
        max_length=20, choices=Localidade, default=Localidade.BAIRRO
    )
    ativo = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo_localidade__in=Localidade.values),
                name="bairro_localidade_valida",
            )
        ]


class Especie(RegistroDatado):
    def __str__(self) -> str:
        return self.nome_popular

    nome_popular = models.CharField(max_length=120)
    nome_cientifico = models.CharField(max_length=150, unique=True)
    familia_botanica = models.CharField(max_length=100, blank=True)
    nativa = models.BooleanField(null=True, blank=True)
    descricao_botanica = models.TextField(blank=True)
    ativo = models.BooleanField(default=True)


class CategoriaDenuncia(RegistroDatado):
    def __str__(self) -> str:
        return self.nome

    nome = models.CharField(max_length=80, unique=True)
    descricao = models.CharField(max_length=255, blank=True)
    ativo = models.BooleanField(default=True)


class CondicaoFitossanitaria(RegistroDatado):
    codigo = models.CharField(
        max_length=25,
        unique=True,
        validators=[
            RegexValidator(
                r"\A[A-Z][A-Z0-9_]*\Z",
                "Use letras maiúsculas, números e sublinhado, começando com uma letra.",
            )
        ],
    )
    nome = models.CharField(max_length=100)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(Lower("nome"), name="condicao_nome_unico"),
        ]
