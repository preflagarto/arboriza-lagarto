from django.contrib.auth.decorators import login_not_required
from django.http import Http404
from django.utils.decorators import method_decorator
from django.views.decorators.vary import vary_on_headers
from django.views.generic import ListView
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from comum.filtros import filtros_validados
from comum.http import Paginacao, exportar_relatorio
from identidade.permissoes import EquipeTecnica
from participacao.selectors import indicadores_denuncias, resolucao_publica

from .forms import FiltrosCatalogo, filtros_visuais
from .models import Acao, Arvore, FotoArvore, Porte
from .selectors import (
    arvores_publicas,
    indicadores_arvores,
    resumo_portal,
)
from .services import gravar_arvore, registrar_intervencao


@method_decorator(login_not_required, name="dispatch")
@method_decorator(
    vary_on_headers("HX-Target", "HX-History-Restore-Request"), name="dispatch"
)
class CatalogoPublico(ListView):
    """A consulta ao inventário municipal é pública (RN01)."""

    template_name = "inventario/catalogo.html"
    context_object_name = "arvores"
    paginate_by = 50

    def get_queryset(self):
        self.filtros = filtros_visuais(self.request.GET)
        if not self.filtros.is_valid():
            return Arvore.objects.none()
        return arvores_publicas(**self.filtros.cleaned_data)

    def render_to_response(self, context, **kwargs):
        context["filtros"] = self.filtros
        context["filtros_ativos"] = any(
            self.request.GET.get(campo)
            for campo in ("busca", "bairro", "especie", "estado", "nativas")
        )
        if (
            self.request.headers.get("HX-Target") == "resultados"
            and self.request.headers.get("HX-History-Restore-Request") != "true"
        ):
            self.template_name = "inventario/catalogo_resultados.html"
        else:
            context["resumo"] = resumo_portal()
            context["resolucao"] = resolucao_publica()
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
            "qr_code_svg_url",
            "qr_code_png_url",
        )


def catalogo_filtrado(query_params):
    return arvores_publicas(**filtros_validados(FiltrosCatalogo(query_params)))


class ArvoresPublicas(ReadOnlyModelViewSet):
    """A lista de árvores e os dados de cada marcador são públicos (RN01)."""

    permission_classes = [AllowAny]
    serializer_class = ArvorePublicaSerializer
    pagination_class = Paginacao
    lookup_field = "uuid"

    def get_permissions(self):
        if self.action in ("create", "partial_update"):
            return [EquipeTecnica()]
        return super().get_permissions()

    def create(self, request):
        return self._gravar(request, None)

    def partial_update(self, request, uuid):
        return self._gravar(request, uuid)

    def _gravar(self, request, uuid):
        entrada = EntradaArvore(data=request.data, partial=uuid is not None)
        entrada.is_valid(raise_exception=True)
        dados = dict(entrada.validated_data)
        try:
            arvore = gravar_arvore(
                autor=request.user,
                uuid=uuid,
                substituir=dados.pop("substituir_foto", None),
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                dados=dados,
            )
        except Arvore.DoesNotExist as erro:
            raise Http404 from erro
        return Response(
            self.get_serializer(arvores_publicas().get(pk=arvore.pk)).data,
            status=200 if uuid else 201,
        )

    def get_queryset(self):
        return catalogo_filtrado(self.request.query_params)


class EntradaIntervencao(serializers.Serializer):
    tipo_acao = serializers.ChoiceField(choices=Acao.choices)
    data_intervencao = serializers.DateField()
    parecer_tecnico = serializers.CharField()
    estado_resultante = serializers.CharField(max_length=25)


class Intervencoes(APIView):
    permission_classes = [EquipeTecnica]

    def post(self, request, uuid):
        entrada = EntradaIntervencao(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            evento = registrar_intervencao(
                autor=request.user,
                arvore_uuid=uuid,
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                **entrada.validated_data,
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
        return exportar_relatorio(
            request.query_params.get("formato", "csv"),
            "arvores",
            ("Código", "Espécie", "Bairro", "Estado"),
            linhas.iterator(),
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


class EntradaArvore(serializers.Serializer):
    especie = serializers.UUIDField()
    bairro = serializers.UUIDField()
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    endereco_referencia = serializers.CharField(max_length=255)
    porte_estimado = serializers.ChoiceField(choices=Porte.choices)
    estado_fitossanitario = serializers.CharField(max_length=25)
    observacoes = serializers.CharField(required=False, allow_blank=True)
    substituir_foto = serializers.UUIDField(required=False)
