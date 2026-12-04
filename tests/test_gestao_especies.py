import pytest
from django.urls import reverse

from catalogos.models import Especie

pytestmark = pytest.mark.django_db


def test_listagem_e_cadastro_na_mesma_tela(client, admin, tecnico, cidadao):
    url = reverse("gestao-especies")
    dados = {
        "nome_popular": "Oiti",
        "nome_cientifico": "Licania tomentosa",
        "ativo": "on",
    }
    assert client.get(url).status_code == 302
    client.force_login(cidadao)
    assert client.get(url).status_code == 403
    client.force_login(tecnico)
    assert client.get(url).status_code == 200
    assert client.post(url, dados).status_code == 403
    client.force_login(admin)
    resposta = client.post(url, dados, follow=True)
    assert resposta.redirect_chain == [(url, 302)]
    assert "Oiti" in resposta.content.decode()
    especie = Especie.objects.get(nome_cientifico=dados["nome_cientifico"])
    assert especie.ativo and especie.nativa is None
    resposta = client.post(url, dados)
    assert "nome_cientifico" in resposta.context["cadastro"].errors
    assert especie in resposta.context["pagina"]
