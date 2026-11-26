from django.views.generic import ListView
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Arvore
from .selectors import arvores_publicas


class CatalogoPublico(ListView):
    """A consulta ao inventário municipal é pública (RN01)."""

    template_name = "inventario/catalogo.html"
    context_object_name = "arvores"
    paginate_by = 50

    def get_queryset(self):
        return arvores_publicas()


class ArvorePublicaSerializer(serializers.ModelSerializer):
    especie = serializers.CharField(source="especie.nome_popular")
    bairro = serializers.CharField(source="bairro.nome")

    class Meta:
        model = Arvore
        fields = (
            "uuid",
            "codigo_identificador",
            "especie",
            "bairro",
            "estado_fitossanitario",
            "latitude",
            "longitude",
        )


class PaginacaoCatalogo(PageNumberPagination):
    page_size = 50


class ArvoresPublicas(ReadOnlyModelViewSet):
    """A lista de árvores e os dados de cada marcador são públicos (RN01)."""

    permission_classes = [AllowAny]
    serializer_class = ArvorePublicaSerializer
    pagination_class = PaginacaoCatalogo
    lookup_field = "uuid"

    def get_queryset(self):
        return arvores_publicas()
