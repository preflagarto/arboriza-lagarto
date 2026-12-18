from django.db import models

from comum.models import Foto, RegistroDatado, RegistroPublico


class StatusDenuncia(models.TextChoices):
    ABERTA = "ABERTA", "Aberta"
    EM_ANALISE = "EM_ANALISE", "Em análise"
    VISTORIA_AGENDADA = "VISTORIA_AGENDADA", "Vistoria agendada"
    CONCLUIDA = "CONCLUIDA", "Concluída"
    IMPROCEDENTE = "IMPROCEDENTE", "Improcedente"


class OrigemFoto(models.TextChoices):
    EVIDENCIA_CIDADAO = "EVIDENCIA_CIDADAO", "Evidência do cidadão"
    PROVIDENCIA_TECNICA = "PROVIDENCIA_TECNICA", "Providência técnica"


class StatusEmail(models.TextChoices):
    PENDENTE = "PENDENTE", "Pendente"
    ENVIADO = "ENVIADO", "Enviado"
    FALHA = "FALHA", "Falha"


class Comentario(RegistroDatado):
    arvore = models.ForeignKey("inventario.Arvore", on_delete=models.PROTECT)
    cidadao = models.ForeignKey("identidade.Cidadao", on_delete=models.PROTECT)
    texto = models.TextField()
    oculto = models.BooleanField(default=False)
    pendente_moderacao = models.BooleanField(default=False, db_default=False)
    motivo_moderacao = models.CharField(max_length=500, blank=True)
    administrador_moderacao = models.ForeignKey(
        "identidade.Servidor", on_delete=models.PROTECT, null=True, blank=True
    )
    moderado_em = models.DateTimeField(null=True, blank=True)
    excluido_pelo_autor = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(oculto=False)
                | (
                    models.Q(
                        administrador_moderacao__isnull=False, moderado_em__isnull=False
                    )
                    & ~models.Q(motivo_moderacao="")
                ),
                name="comentario_moderacao_identificada",
            )
        ]


class ConfiguracaoComentarios(RegistroDatado):
    publicacao_ativa = models.BooleanField(default=True)
    moderacao_previa = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(pk=1), name="configuracao_comentarios_unica"
            )
        ]


class Denuncia(RegistroDatado):
    protocolo = models.CharField(max_length=16, unique=True)
    cidadao = models.ForeignKey("identidade.Cidadao", on_delete=models.PROTECT)
    categoria = models.ForeignKey(
        "catalogos.CategoriaDenuncia", on_delete=models.PROTECT
    )
    arvore = models.ForeignKey(
        "inventario.Arvore", on_delete=models.PROTECT, null=True, blank=True
    )
    bairro = models.ForeignKey("catalogos.Bairro", on_delete=models.PROTECT)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    endereco_referencia = models.CharField(max_length=255, blank=True)
    descricao = models.TextField()
    status = models.CharField(
        max_length=25, choices=StatusDenuncia, default=StatusDenuncia.ABERTA
    )
    parecer_final = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    arvore__isnull=False, latitude__isnull=True, longitude__isnull=True
                )
                | models.Q(
                    arvore__isnull=True,
                    latitude__isnull=False,
                    longitude__isnull=False,
                    latitude__range=(-90, 90),
                    longitude__range=(-180, 180),
                ),
                name="denuncia_arvore_ou_ponto",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=StatusDenuncia.values),
                name="denuncia_status_valido",
            ),
        ]


class TramitacaoDenuncia(RegistroPublico):
    denuncia = models.ForeignKey(
        Denuncia, on_delete=models.PROTECT, related_name="tramitacoes"
    )
    servidor = models.ForeignKey("identidade.Servidor", on_delete=models.PROTECT)
    status_anterior = models.CharField(max_length=25, choices=StatusDenuncia)
    status_novo = models.CharField(max_length=25, choices=StatusDenuncia)
    parecer_tecnico = models.TextField()
    observacoes_vistoria = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status_anterior__in=StatusDenuncia.values,
                    status_novo__in=StatusDenuncia.values,
                ),
                name="tramitacao_status_valido",
            )
        ]


class FotoDenuncia(Foto):
    denuncia = models.ForeignKey(
        Denuncia, on_delete=models.PROTECT, related_name="fotos"
    )
    tramitacao = models.ForeignKey(
        TramitacaoDenuncia, on_delete=models.PROTECT, null=True, blank=True
    )
    origem = models.CharField(max_length=25, choices=OrigemFoto)

    class Meta(Foto.Meta):
        constraints = [
            *Foto.Meta.constraints,
            models.CheckConstraint(
                condition=models.Q(
                    origem=OrigemFoto.EVIDENCIA_CIDADAO, tramitacao__isnull=True
                )
                | models.Q(
                    origem=OrigemFoto.PROVIDENCIA_TECNICA, tramitacao__isnull=False
                ),
                name="foto_denuncia_origem",
            ),
        ]


class Notificacao(RegistroPublico):
    cidadao = models.ForeignKey("identidade.Cidadao", on_delete=models.PROTECT)
    denuncia = models.ForeignKey(Denuncia, on_delete=models.PROTECT)
    tramitacao = models.ForeignKey(TramitacaoDenuncia, on_delete=models.PROTECT)
    titulo = models.CharField(max_length=150)
    mensagem = models.TextField()
    status_envio_email = models.CharField(
        max_length=20, choices=StatusEmail, default=StatusEmail.PENDENTE
    )
    enviada_email_em = models.DateTimeField(null=True, blank=True)
    lida = models.BooleanField(default=False)
    lida_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tramitacao", "cidadao"], name="notificacao_evento_destinatario"
            ),
            models.CheckConstraint(
                condition=models.Q(status_envio_email__in=StatusEmail.values),
                name="notificacao_status_valido",
            ),
        ]
