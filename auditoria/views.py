from django import forms
from rest_framework import serializers
from rest_framework.generics import ListAPIView

from comum.filtros import filtros_validados
from comum.http import Paginacao
from identidade.permissoes import Administrador

from .models import AcaoAuditoria, LogAuditoria
from .selectors import consultar_logs


class Filtros(forms.Form):
    usuario = forms.UUIDField(label="Responsável", required=False)
    acao = forms.ChoiceField(
        label="Ação", choices=[("", "Todas"), *AcaoAuditoria.choices], required=False
    )
    inicio = forms.DateField(label="De", required=False)
    fim = forms.DateField(label="Até", required=False)

    def clean(self):
        dados = super().clean() or {}
        if dados.get("inicio") and dados.get("fim") and dados["inicio"] > dados["fim"]:
            raise forms.ValidationError(
                "A data final deve ser igual ou posterior à inicial."
            )
        return dados


class Registro(serializers.ModelSerializer):
    usuario = serializers.UUIDField(source="servidor.usuario.uuid")

    class Meta:
        model = LogAuditoria
        fields = (
            "usuario",
            "tipo_acao",
            "entidade_afetada",
            "id_registro_afetado",
            "criado_em",
            "dados_anteriores",
            "dados_novos",
        )


class Auditoria(ListAPIView):
    permission_classes = [Administrador]
    pagination_class = Paginacao
    serializer_class = Registro

    def get_queryset(self):
        valores = filtros_validados(Filtros(self.request.query_params))
        return consultar_logs(**valores)
