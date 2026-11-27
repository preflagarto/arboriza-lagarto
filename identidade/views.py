from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Perfil, Servidor
from .permissoes import Administrador
from .services import criar_usuario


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

    def post(self, request):
        entrada = EntradaServidor(data=request.data)
        entrada.is_valid(raise_exception=True)
        dados = dict(entrada.validated_data)
        servidor = Servidor(matricula=dados.pop("matricula"), cargo=dados.pop("cargo"))
        usuario = criar_usuario(autor=request.user, servidor=servidor, **dados)
        return Response({"uuid": usuario.uuid, "perfil": usuario.perfil}, status=201)
