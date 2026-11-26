from django.db import models

from comum.models import Foto, RegistroDatado, RegistroPublico


class Porte(models.TextChoices):
    PEQUENO = "PEQUENO", "Pequeno"
    MEDIO = "MEDIO", "Médio"
    GRANDE = "GRANDE", "Grande"


class Estado(models.TextChoices):
    SAUDAVEL = "SAUDAVEL", "Saudável"
    EM_TRATAMENTO = "EM_TRATAMENTO", "Em tratamento"
    RISCO_DE_QUEDA = "RISCO_DE_QUEDA", "Risco de queda"
    SUPRIMIDA = "SUPRIMIDA", "Suprimida"


class Acao(models.TextChoices):
    PODA = "PODA", "Poda"
    TRATAMENTO_FITOSSANITARIO = "TRATAMENTO_FITOSSANITARIO", "Tratamento fitossanitário"
    TRANSPLANTE = "TRANSPLANTE", "Transplante"
    SUPRESSAO = "SUPRESSAO", "Supressão"


class Arvore(RegistroDatado):
    codigo_identificador = models.CharField(max_length=12, unique=True)
    especie = models.ForeignKey("catalogos.Especie", on_delete=models.PROTECT)
    bairro = models.ForeignKey("catalogos.Bairro", on_delete=models.PROTECT)
    servidor_cadastro = models.ForeignKey(
        "identidade.Servidor", on_delete=models.PROTECT
    )
    porte_estimado = models.CharField(max_length=20, choices=Porte)
    estado_fitossanitario = models.CharField(max_length=25, choices=Estado)
    endereco_referencia = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    slug_url = models.SlugField(max_length=100, unique=True)
    qr_code_svg_url = models.CharField(max_length=500, blank=True)
    qr_code_png_url = models.CharField(max_length=500, blank=True)
    contador_acessos = models.PositiveBigIntegerField(default=0)
    observacoes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["latitude", "longitude"], name="arvore_coordenadas_unicas"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    latitude__range=(-90, 90), longitude__range=(-180, 180)
                ),
                name="arvore_ponto_wgs84",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    porte_estimado__in=Porte.values,
                    estado_fitossanitario__in=Estado.values,
                ),
                name="arvore_classificacao_valida",
            ),
        ]


class FotoArvore(Foto):
    arvore = models.ForeignKey(Arvore, on_delete=models.PROTECT, related_name="fotos")
    servidor_upload = models.ForeignKey("identidade.Servidor", on_delete=models.PROTECT)
    formato = models.CharField(max_length=10, default="webp")
    principal = models.BooleanField(default=False)
    ativa = models.BooleanField(default=True)

    class Meta(Foto.Meta):
        constraints = [
            *Foto.Meta.constraints,
            models.UniqueConstraint(
                fields=["arvore"],
                condition=models.Q(principal=True, ativa=True),
                name="arvore_uma_foto_principal",
            ),
        ]


class Intervencao(RegistroPublico):
    arvore = models.ForeignKey(
        Arvore, on_delete=models.PROTECT, related_name="intervencoes"
    )
    servidor = models.ForeignKey("identidade.Servidor", on_delete=models.PROTECT)
    tipo_acao = models.CharField(max_length=35, choices=Acao)
    data_intervencao = models.DateField()
    parecer_tecnico = models.TextField()
    estado_anterior = models.CharField(max_length=25, choices=Estado)
    estado_resultante = models.CharField(max_length=25, choices=Estado)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    tipo_acao__in=Acao.values,
                    estado_anterior__in=Estado.values,
                    estado_resultante__in=Estado.values,
                ),
                name="intervencao_valida",
            ),
            models.CheckConstraint(
                condition=~models.Q(tipo_acao=Acao.SUPRESSAO)
                | models.Q(estado_resultante=Estado.SUPRIMIDA),
                name="intervencao_supressao",
            ),
        ]


class FotoIntervencao(Foto):
    intervencao = models.ForeignKey(
        Intervencao, on_delete=models.PROTECT, related_name="fotos"
    )
