from django import forms
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.storage import storages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from comum.filtros import filtros_validados
from comum.http import Paginacao, exportar_csv
from identidade.permissoes import ContaAtiva, EquipeTecnica

from .models import Denuncia, StatusDenuncia
from .selectors import anexos_visiveis, denuncias_visiveis
from .services import tramitar_denuncia


class FiltrosDenuncias(forms.Form):
    status = forms.ChoiceField(choices=StatusDenuncia.choices, required=False)
    bairro = forms.UUIDField(required=False)
    data_abertura = forms.DateField(required=False)
    arvore = forms.UUIDField(required=False)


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
            arquivo = storages["anexos_denuncias"].open(foto.url_arquivo, "rb")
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
        return exportar_csv(
            "denuncias.csv",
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
                autor=request.user, denuncia_uuid=uuid, **entrada.validated_data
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
