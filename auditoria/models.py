from django.db import models


class AcaoAuditoria(models.TextChoices):
    REVISAO_LEGADO = "REVISAO_LEGADO", "Revisão de ficha legada"
    CADASTRO_ARVORE = "CADASTRO_ARVORE", "Cadastro de árvore"
    EDICAO_ARVORE = "EDICAO_ARVORE", "Edição de árvore"
    REGISTRO_INTERVENCAO = "REGISTRO_INTERVENCAO", "Registro de intervenção"
    TRAMITACAO_DENUNCIA = "TRAMITACAO_DENUNCIA", "Tramitação de denúncia"
    MODERACAO_COMENTARIO = "MODERACAO_COMENTARIO", "Moderação de comentário"
    GESTAO_USUARIO = "GESTAO_USUARIO", "Gestão de usuário"
    GESTAO_PARAMETRO = "GESTAO_PARAMETRO", "Gestão de parâmetro"


class LogAuditoria(models.Model):
    servidor = models.ForeignKey("identidade.Servidor", on_delete=models.PROTECT)
    tipo_acao = models.CharField(max_length=35, choices=AcaoAuditoria)
    entidade_afetada = models.CharField(max_length=60)
    id_registro_afetado = models.CharField(max_length=64)
    dados_anteriores = models.JSONField(null=True, blank=True)
    dados_novos = models.JSONField(null=True, blank=True)
    ip_origem = models.GenericIPAddressField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo_acao__in=AcaoAuditoria.values),
                name="auditoria_acao_valida",
            )
        ]
