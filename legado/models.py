from django.db import models

from comum.models import RegistroPublico

from .formato import PHOTOS


class Situacao(models.TextChoices):
    PENDENTE = "PENDENTE", "Em revisão"
    ESPECIE = "ESPECIE", "Ficha de espécie"
    PUBLICADA = "PUBLICADA", "Exemplar confirmado"


class FichaLegada(RegistroPublico):
    id_origem = models.PositiveBigIntegerField(unique=True)
    # Retrato da linha SQLite, inclusive os textos originais de datas e caminhos.
    dados = models.JSONField()
    inventario = models.JSONField()
    importada_em = models.DateTimeField(auto_now_add=True)
    situacao = models.CharField(
        max_length=10, choices=Situacao, default=Situacao.PENDENTE
    )
    especie = models.ForeignKey(
        "catalogos.Especie", on_delete=models.PROTECT, null=True
    )
    arvore = models.OneToOneField(
        "inventario.Arvore", on_delete=models.PROTECT, null=True
    )
    revisor = models.ForeignKey(
        "identidade.Servidor", on_delete=models.PROTECT, null=True
    )
    revisada_em = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="legado_revisao_coerente",
                condition=(
                    models.Q(
                        situacao=Situacao.PENDENTE,
                        especie__isnull=True,
                        arvore__isnull=True,
                        revisor__isnull=True,
                        revisada_em__isnull=True,
                    )
                    | models.Q(
                        situacao=Situacao.ESPECIE,
                        especie__isnull=False,
                        arvore__isnull=True,
                        revisor__isnull=False,
                        revisada_em__isnull=False,
                    )
                    | models.Q(
                        situacao=Situacao.PUBLICADA,
                        especie__isnull=False,
                        arvore__isnull=False,
                        revisor__isnull=False,
                        revisada_em__isnull=False,
                    )
                ),
            )
        ]


class FotoLegada(RegistroPublico):
    ficha = models.ForeignKey(
        FichaLegada, related_name="fotos", on_delete=models.CASCADE
    )
    tipo = models.CharField(max_length=12, choices=PHOTOS)
    caminho = models.TextField()
    formato = models.CharField(max_length=5)
    sha256 = models.CharField(max_length=64)
    conteudo = models.BinaryField()
    miniatura = models.BinaryField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["ficha", "tipo"], name="legado_foto_por_tipo"
            ),
            models.CheckConstraint(
                condition=models.Q(tipo__in=list(PHOTOS)), name="legado_tipo_foto"
            ),
        ]
