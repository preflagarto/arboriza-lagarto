from io import BytesIO
from uuid import UUID

from django import forms
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import storages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.filtros import filtros_validados
from comum.http import Paginacao, exportar_relatorio
from identidade.permissoes import Administrador, CidadaoAtivo, ContaAtiva, EquipeTecnica
from inventario.models import Arvore

from .models import Comentario, Denuncia, StatusDenuncia
from .selectors import anexos_visiveis, comentarios_publicos, denuncias_visiveis
from .services import (
    abrir_denuncia,
    alterar_comentario,
    comentar,
    moderar_comentario,
    tramitar_denuncia,
)


class ArvoreDaDenuncia(forms.CharField):
    """Aceita o código da placa, usado pela equipe, ou o UUID usado pela API."""

    def clean(self, value):
        texto = super().clean(value)
        if not texto:
            return None
        try:
            return UUID(texto)
        except ValueError:
            pass
        uuid = (
            Arvore.objects.filter(codigo_identificador__iexact=texto)
            .values_list("uuid", flat=True)
            .first()
        )
        if uuid is None:
            raise forms.ValidationError(
                "Nenhuma árvore tem este código. Exemplo de código: LAG-000001."
            )
        return uuid


class FiltrosDenuncias(forms.Form):
    status = forms.ChoiceField(
        label="Situação", choices=StatusDenuncia.choices, required=False
    )
    bairro = forms.UUIDField(required=False)
    data_abertura = forms.DateField(
        label="Data de abertura",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    arvore = ArvoreDaDenuncia(label="Código da árvore", required=False)


def fila_filtrada(request):
    return denuncias_visiveis(
        request.user, **filtros_validados(FiltrosDenuncias(request.query_params))
    )


class DenunciaSerializer(serializers.ModelSerializer):
    categoria = serializers.CharField(source="categoria.nome")
    bairro = serializers.CharField(source="bairro.nome")

    class Meta:
        model = Denuncia
        fields = (
            "uuid",
            "protocolo",
            "status",
            "categoria",
            "bairro",
            "criado_em",
            "parecer_final",
        )


class FilaDenuncias(ListAPIView):
    permission_classes = [ContaAtiva]
    serializer_class = DenunciaSerializer
    pagination_class = Paginacao

    def get_permissions(self):
        return [CidadaoAtivo()] if self.request.method == "POST" else [ContaAtiva()]

    def post(self, request):
        entrada = EntradaDenuncia(data=request.data)
        entrada.is_valid(raise_exception=True)
        denuncia = abrir_denuncia(
            autor=request.user,
            fotos=tuple(request.FILES.getlist("fotos")),
            descricoes=tuple(request.POST.getlist("descricoes")),
            **entrada.validated_data,
        )
        return Response(DenunciaSerializer(denuncia).data, status=201)

    def get_queryset(self):
        return fila_filtrada(self.request)


class DetalheDenuncia(APIView):
    permission_classes = [ContaAtiva]

    def get(self, request, uuid):
        denuncia = get_object_or_404(denuncias_visiveis(request.user), uuid=uuid)
        return Response(
            {
                **DenunciaSerializer(denuncia).data,
                "descricao": denuncia.descricao,
                "arvore": denuncia.arvore.uuid if denuncia.arvore else None,
                "latitude": denuncia.latitude,
                "longitude": denuncia.longitude,
                "endereco_referencia": denuncia.endereco_referencia,
                "tramitacoes": list(
                    denuncia.tramitacoes.order_by("criado_em", "pk").values(
                        "uuid",
                        "status_anterior",
                        "status_novo",
                        "parecer_tecnico",
                        "observacoes_vistoria",
                        "criado_em",
                    )
                ),
                "anexos": list(
                    anexos_visiveis(request.user, uuid)
                    .order_by("pk")
                    .values("uuid", "texto_alternativo")
                ),
            }
        )


class AnexoDenuncia(APIView):
    permission_classes = [ContaAtiva]

    def get(self, request, uuid, anexo_uuid):
        foto = get_object_or_404(anexos_visiveis(request.user, uuid), uuid=anexo_uuid)
        try:
            arquivo = (
                BytesIO(bytes(foto.conteudo))
                if foto.conteudo is not None
                else storages["anexos_denuncias"].open(foto.url_arquivo, "rb")
            )
        except (FileNotFoundError, SuspiciousFileOperation) as exc:
            raise Http404 from exc
        return FileResponse(
            arquivo,
            as_attachment=True,
            filename=f"{foto.uuid}.webp",
            content_type="image/webp",
            headers={"Cache-Control": "private, no-store"},
        )


class ExportacaoDenuncias(APIView):
    permission_classes = [EquipeTecnica]

    def get(self, request):
        linhas = fila_filtrada(request).values_list(
            "protocolo", "status", "categoria__nome", "bairro__nome"
        )
        return exportar_relatorio(
            request.query_params.get("formato", "csv"),
            "denuncias",
            ("Protocolo", "Status", "Categoria", "Bairro"),
            linhas.iterator(),
        )


class EntradaTramitacao(serializers.Serializer):
    status_novo = serializers.ChoiceField(choices=StatusDenuncia.choices)
    parecer_tecnico = serializers.CharField()
    observacoes_vistoria = serializers.CharField(required=False, allow_blank=True)


class Tramitacoes(APIView):
    permission_classes = [EquipeTecnica]

    def post(self, request, uuid):
        entrada = EntradaTramitacao(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            evento = tramitar_denuncia(
                autor=request.user,
                denuncia_uuid=uuid,
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                **entrada.validated_data,
            )
        except Denuncia.DoesNotExist as exc:
            raise Http404 from exc
        return Response(
            {
                "uuid": evento.uuid,
                "status_anterior": evento.status_anterior,
                "status_novo": evento.status_novo,
            },
            status=201,
        )


class EntradaDenuncia(serializers.Serializer):
    categoria = serializers.UUIDField()
    descricao = serializers.CharField()
    arvore = serializers.UUIDField(required=False)
    bairro = serializers.UUIDField(required=False)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False)
    endereco_referencia = serializers.CharField(
        max_length=255, required=False, allow_blank=True
    )


class TextoComentario(serializers.Serializer):
    texto = serializers.CharField()


class ComentariosArvore(APIView):
    def get_permissions(self):
        # RN15: a leitura é pública e a publicação exige conta de cidadão.
        return [CidadaoAtivo()] if self.request.method == "POST" else [AllowAny()]

    def get(self, request, uuid):
        get_object_or_404(Arvore, uuid=uuid)
        return Response(
            [
                {
                    "uuid": c.uuid,
                    "autor": c.cidadao.usuario.nome_completo,
                    "criado_em": c.criado_em,
                    "texto": c.texto,
                }
                for c in comentarios_publicos(uuid)
            ]
        )

    def post(self, request, uuid):
        entrada = TextoComentario(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            item = comentar(
                autor=request.user, arvore_uuid=uuid, **entrada.validated_data
            )
        except Arvore.DoesNotExist as erro:
            raise Http404 from erro
        return Response({"uuid": item.uuid}, status=201)


class MeuComentario(APIView):
    permission_classes = [CidadaoAtivo]

    def patch(self, request, uuid):
        entrada = TextoComentario(data=request.data)
        entrada.is_valid(raise_exception=True)
        return self.alterar(request, uuid, entrada.validated_data["texto"])

    def delete(self, request, uuid):
        return self.alterar(request, uuid, None)

    def alterar(self, request, uuid, texto):
        try:
            alterar_comentario(autor=request.user, uuid=uuid, texto=texto)
        except Comentario.DoesNotExist as erro:
            raise Http404 from erro
        return Response(status=204)


class Motivo(serializers.Serializer):
    motivo = serializers.CharField(max_length=500)


class Moderar(APIView):
    permission_classes = [Administrador]

    def post(self, request, uuid):
        entrada = Motivo(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            moderar_comentario(autor=request.user, uuid=uuid, **entrada.validated_data)
        except Comentario.DoesNotExist as erro:
            raise Http404 from erro
        return Response(status=204)


class FilaModeracao(ListAPIView):
    permission_classes = [Administrador]
    pagination_class = Paginacao

    class Saida(serializers.ModelSerializer):
        class Meta:
            model = Comentario
            fields = (
                "uuid",
                "texto",
                "oculto",
                "pendente_moderacao",
                "motivo_moderacao",
                "excluido_pelo_autor",
                "criado_em",
            )

    serializer_class = Saida
    queryset = Comentario.objects.order_by("-criado_em", "-pk")
