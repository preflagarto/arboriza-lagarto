from django.http import Http404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Perfil, Servidor, Usuario
from .permissoes import Administrador
from .services import criar_usuario, editar_servidor


class EntradaServidor(serializers.Serializer):
    nome_completo = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, max_length=128
    )
    perfil = serializers.ChoiceField(choices=[Perfil.TECNICO, Perfil.ADMINISTRADOR])
    matricula = serializers.CharField(max_length=30)
    cargo = serializers.CharField(max_length=100)


class CadastroServidor(APIView):
    permission_classes = [Administrador]

    def get(self, request):
        return Response(
            list(
                Usuario.objects.filter(servidor__isnull=False)
                .order_by("nome_completo")
                .values(
                    "uuid",
                    "nome_completo",
                    "perfil",
                    "is_active",
                    "servidor__matricula",
                    "servidor__cargo",
                )
            )
        )

    def post(self, request):
        entrada = EntradaServidor(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = dict(entrada.validated_data)
        servidor = Servidor(matricula=dados.pop("matricula"), cargo=dados.pop("cargo"))
        usuario = criar_usuario(autor=request.user, servidor=servidor, **dados)
        return Response({"uuid": usuario.uuid, "perfil": usuario.perfil}, status=201)


class AlteracaoServidor(EntradaServidor):
    password = None  # type: ignore[assignment]
    is_active = serializers.BooleanField(required=False)


class ServidorAdministrado(APIView):
    permission_classes = [Administrador]

    def patch(self, request, uuid):
        entrada = AlteracaoServidor(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        try:
            conta = editar_servidor(
                autor=request.user, uuid=uuid, alteracoes=entrada.validated_data
            )
        except Usuario.DoesNotExist as erro:
            raise Http404 from erro
        return Response(
            {"uuid": conta.uuid, "perfil": conta.perfil, "is_active": conta.is_active}
        )
