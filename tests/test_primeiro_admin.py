from io import StringIO

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from identidade.models import Perfil, Servidor, Usuario
from identidade.primeiro_admin import CHAVE_CONVITE


@pytest.mark.django_db
def test_primeiro_administrador_pelo_navegador(client):
    saida = StringIO()
    call_command("preparar_administrador", stdout=saida)
    codigo = saida.getvalue().split()[-1]
    rota = reverse("primeiro-administrador")
    dados = dict(
        nome_completo="Ana Silva",
        email="ana@example.org",
        matricula="T42",
        cargo="Gestora",
        senha="Arvore!4638Segura",
        confirmacao="Arvore!4638Segura",
        codigo="incorreto",
    )
    assert client.get(rota).status_code == 200
    assert client.post(rota, dados).status_code == 200
    assert not Servidor.objects.exists()
    assert (
        client.post(
            rota, {**dados, "codigo": codigo, "confirmacao": "outra"}
        ).status_code
        == 200
    )
    assert not Usuario.objects.exists()
    assert client.post(rota, {**dados, "codigo": codigo}).url == reverse("conta-login")
    conta = Usuario.objects.get(perfil=Perfil.ADMINISTRADOR)
    assert conta.servidor is not None
    assert conta.servidor.matricula == "T42" and conta.check_password(dados["senha"])
    assert cache.get(CHAVE_CONVITE) is None
    assert client.get(rota).status_code == 404
    with pytest.raises(CommandError):
        call_command("preparar_administrador")
