from django.contrib.auth.decorators import login_not_required
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_safe
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.http import Paginacao
from identidade.permissoes import EquipeTecnica
from inventario.models import Arvore, Estado, Porte

from .exportacao import catalogo, html_ficha, pacote_offline
from .formato import PHOTOS, filename_for, institutional_assets
from .models import FichaLegada, FotoLegada, Situacao
from .selectors import fichas_catalogo, fichas_revisao
from .services import revisar_ficha


class FotoRevisaoSerializer(serializers.ModelSerializer):
    url = serializers.HyperlinkedIdentityField(
        view_name="foto-legada", lookup_field="uuid"
    )

    class Meta:
        model = FotoLegada
        fields = ("tipo", "caminho", "sha256", "url")


class FichaSerializer(serializers.ModelSerializer):
    fotos = FotoRevisaoSerializer(many=True, read_only=True)
    revisor = serializers.UUIDField(source="revisor.uuid", allow_null=True)
    especie = serializers.UUIDField(source="especie.uuid", allow_null=True)
    arvore = serializers.UUIDField(source="arvore.uuid", allow_null=True)

    class Meta:
        model = FichaLegada
        fields = (
            "uuid",
            "id_origem",
            "dados",
            "inventario",
            "situacao",
            "fotos",
            "revisor",
            "revisada_em",
            "especie",
            "arvore",
        )


class FilaRevisao(ListAPIView):
    permission_classes = [EquipeTecnica]
    serializer_class = FichaSerializer
    pagination_class = Paginacao

    def get_queryset(self):
        situacao = self.request.query_params.get("situacao", "")
        if situacao and situacao not in Situacao.values:
            raise serializers.ValidationError({"situacao": "Situação inválida."})
        return fichas_revisao(situacao)


class EntradaRevisao(serializers.Serializer):
    situacao = serializers.ChoiceField(choices=[Situacao.ESPECIE, Situacao.PUBLICADA])
    especie = serializers.UUIDField()
    bairro = serializers.UUIDField(required=False)
    endereco_referencia = serializers.CharField(max_length=255, required=False)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    porte_estimado = serializers.ChoiceField(choices=Porte.choices, required=False)
    estado_fitossanitario = serializers.ChoiceField(
        choices=Estado.choices, required=False
    )
    foto_confirmada = serializers.ChoiceField(
        choices=list(PHOTOS.items()), required=False
    )

    foto_sha256 = serializers.RegexField(r"^[a-f0-9]{64}$", required=False)


class Revisao(APIView):
    permission_classes = [EquipeTecnica]

    def post(self, request, uuid):
        entrada = EntradaRevisao(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            ficha = revisar_ficha(
                autor=request.user, ficha_uuid=uuid, **entrada.validated_data
            )
        except FichaLegada.DoesNotExist as erro:
            raise Http404 from erro
        return Response(
            {
                "situacao": ficha.situacao,
                "codigo": ficha.arvore.codigo_identificador if ficha.arvore else None,
                "url": reverse("arvore-publica", args=[ficha.arvore.uuid])
                if ficha.arvore
                else None,
            }
        )


# Compatibilidade com a consulta e os downloads públicos do catálogo Flask (RN01).
@login_not_required
@require_safe
def indice(request, offline=False, download=False):
    resposta = HttpResponse(catalogo(offline=offline))
    if download:
        resposta.headers["Content-Disposition"] = 'attachment; filename="index.html"'
    return resposta


@login_not_required
@require_safe
def ficha_historica(request, id_origem, download=False):
    ficha = get_object_or_404(fichas_catalogo(), id_origem=id_origem)
    if ficha.arvore and not download:
        return redirect("arvore-publica", uuid=ficha.arvore.uuid, permanent=True)
    fotos = (
        ficha.fotos.all() if download else ficha.fotos.defer("conteudo", "miniatura")
    )
    resposta = HttpResponse(
        html_ficha(ficha, fotos, offline=download, logos=institutional_assets())
    )
    if download:
        resposta.headers["Content-Disposition"] = (
            f'attachment; filename="{filename_for(ficha.dados)}"'
        )
    return resposta


@login_not_required
@require_safe
def arvore_publica(request, uuid):
    arvore = get_object_or_404(
        Arvore.objects.select_related("especie", "bairro"), uuid=uuid
    )
    ficha = fichas_catalogo().filter(arvore=arvore).first()
    if ficha:
        return HttpResponse(
            html_ficha(
                ficha,
                ficha.fotos.defer("conteudo", "miniatura"),
                offline=False,
                logos=institutional_assets(),
            )
        )
    return render(request, "inventario/arvore.html", {"arvore": arvore})


@login_not_required
@require_safe
def foto_publica(request, uuid=None, caminho=None):
    fotos = FotoLegada.objects.defer("miniatura")
    foto: FotoLegada | None
    if caminho is None:
        foto = get_object_or_404(fotos, uuid=uuid)
    else:
        foto = fotos.filter(caminho=caminho).order_by("pk").first()
        if foto is None:
            raise Http404
    return HttpResponse(bytes(foto.conteudo), content_type=f"image/{foto.formato}")


@login_not_required
@require_safe
def baixar_pacote(request):
    return FileResponse(
        pacote_offline(),
        as_attachment=True,
        filename="arvores-lagarto-site.zip",
        content_type="application/zip",
    )
