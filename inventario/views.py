from django.contrib.auth.decorators import login_not_required
from django.http import Http404
from django.utils.decorators import method_decorator
from django.views.generic import ListView
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from comum.filtros import filtros_validados
from comum.http import Paginacao, exportar_csv
from identidade.permissoes import EquipeTecnica
from participacao.selectors import indicadores_denuncias

from .forms import FiltrosCatalogo
from .models import Acao, Arvore, Estado, FotoArvore
from .selectors import arvores_publicas, indicadores_arvores
from .services import registrar_intervencao


@method_decorator(login_not_required, name="dispatch")
class CatalogoPublico(ListView):
    """A consulta ao inventário municipal é pública (RN01)."""

    template_name = "inventario/catalogo.html"
    context_object_name = "arvores"
    paginate_by = 50

    def get_queryset(self):
        self.filtros = FiltrosCatalogo(self.request.GET)
        if not self.filtros.is_valid():
            return Arvore.objects.none()
        return arvores_publicas(**self.filtros.cleaned_data)

    def render_to_response(self, context, **kwargs):
        context["filtros"] = self.filtros
        return super().render_to_response(
            context, status=400 if self.filtros.errors else 200, **kwargs
        )


class FotoPublicaSerializer(serializers.ModelSerializer):
    class Meta:
        model = FotoArvore
        fields = ("uuid", "url_arquivo", "texto_alternativo", "principal")


class ArvorePublicaSerializer(serializers.ModelSerializer):
    especie = serializers.CharField(source="especie.nome_popular")
    bairro = serializers.CharField(source="bairro.nome")
    fotos = FotoPublicaSerializer(source="fotos_publicas", many=True, read_only=True)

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
            "fotos",
        )


def catalogo_filtrado(query_params):
    return arvores_publicas(**filtros_validados(FiltrosCatalogo(query_params)))


class ArvoresPublicas(ReadOnlyModelViewSet):
    """A lista de árvores e os dados de cada marcador são públicos (RN01)."""

    permission_classes = [AllowAny]
    serializer_class = ArvorePublicaSerializer
    pagination_class = Paginacao
    lookup_field = "uuid"

    def get_queryset(self):
        return catalogo_filtrado(self.request.query_params)


class EntradaIntervencao(serializers.Serializer):
    tipo_acao = serializers.ChoiceField(choices=Acao.choices)
    data_intervencao = serializers.DateField()
    parecer_tecnico = serializers.CharField()
    estado_resultante = serializers.ChoiceField(choices=Estado.choices)


class Intervencoes(APIView):
    permission_classes = [EquipeTecnica]

    def post(self, request, uuid):
        entrada = EntradaIntervencao(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            evento = registrar_intervencao(
                autor=request.user, arvore_uuid=uuid, **entrada.validated_data
            )
        except Arvore.DoesNotExist as exc:
            raise Http404 from exc
        return Response(
            {
                "uuid": evento.uuid,
                "estado_anterior": evento.estado_anterior,
                "estado_resultante": evento.estado_resultante,
            },
            status=201,
        )


class ExportacaoArvores(APIView):
    permission_classes = [EquipeTecnica]

    def get(self, request):
        linhas = (
            catalogo_filtrado(request.query_params)
            .prefetch_related(None)
            .values_list(
                "codigo_identificador",
                "especie__nome_popular",
                "bairro__nome",
                "estado_fitossanitario",
            )
        )
        return exportar_csv(
            "arvores.csv", ("Código", "Espécie", "Bairro", "Estado"), linhas.iterator()
        )


class Indicadores(APIView):
    permission_classes = [EquipeTecnica]

    def get(self, request):
        return Response(
            {
                "arvores": indicadores_arvores(),
                "denuncias_por_status": indicadores_denuncias(request.user),
            }
        )
