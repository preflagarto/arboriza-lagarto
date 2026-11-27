from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from identidade.permissoes import Administrador

from .models import Bairro, CategoriaDenuncia, Especie
from .services import CATALOGOS, gravar_parametro


class BairroSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bairro
        fields = ("uuid", "nome", "tipo_localidade", "ativo")


class EspecieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Especie
        fields = (
            "uuid",
            "nome_popular",
            "nome_cientifico",
            "familia_botanica",
            "descricao_botanica",
            "nativa",
            "ativo",
        )


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoriaDenuncia
        fields = ("uuid", "nome", "descricao", "ativo")


class Parametros(APIView):
    permission_classes = [Administrador]
    tipos = {
        "bairros": BairroSerializer,
        "especies": EspecieSerializer,
        "categorias": CategoriaSerializer,
    }

    def get(self, request, tipo):
        esquema = self.tipos[tipo]
        return Response(esquema(CATALOGOS[tipo].objects.order_by("pk"), many=True).data)

    def post(self, request, tipo):
        esquema = self.tipos[tipo]
        entrada = esquema(data=request.data)
        entrada.is_valid(raise_exception=True)
        item = gravar_parametro(
            autor=request.user, tipo=tipo, dados=entrada.validated_data
        )
        return Response(esquema(item).data, status=201)


class EditarParametro(Parametros):
    http_method_names = ["patch", "options"]

    def patch(self, request, tipo, uuid):
        esquema = self.tipos[tipo]
        atual = get_object_or_404(CATALOGOS[tipo].objects.all(), uuid=uuid)
        entrada = esquema(atual, data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        item = gravar_parametro(
            autor=request.user, tipo=tipo, uuid=uuid, dados=entrada.validated_data
        )
        return Response(esquema(item).data)
