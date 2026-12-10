import pytest
from django.urls import reverse

from catalogos.models import Especie

pytestmark = pytest.mark.django_db


MODAL = '<dialog id="formulario-especie" aria-labelledby="titulo-formulario"'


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
    resposta = client.get(url)
    assert resposta.status_code == 200
    assert MODAL not in resposta.content.decode()
    assert client.post(url, dados).status_code == 403
    client.force_login(admin)
    assert f"{MODAL}>" in client.get(url).content.decode()
    resposta = client.post(url, dados, follow=True)
    assert resposta.redirect_chain == [(url, 302)]
    assert "Oiti" in resposta.content.decode()
    especie = Especie.objects.get(nome_cientifico=dados["nome_cientifico"])
    assert especie.ativo and especie.nativa is None
    resposta = client.post(url, dados)
    assert f"{MODAL} open>" in resposta.content.decode()
    assert "nome_cientifico" in resposta.context["cadastro"].errors
    assert especie in resposta.context["pagina"]


def test_editar_especie_pelo_nome_popular(client, admin, tecnico):
    especie = Especie.objects.create(
        nome_popular="Oiti", nome_cientifico="Licania tomentosa"
    )
    lista = reverse("gestao-especies")
    editar = reverse("editar-especie", args=[especie.uuid])
    dados = {
        "nome_popular": "Oitizeiro",
        "nome_cientifico": especie.nome_cientifico,
        "ativo": "on",
    }
    client.force_login(tecnico)
    assert editar not in client.get(lista).content.decode()
    assert client.get(editar).status_code == 403
    assert client.post(editar, dados).status_code == 403
    client.force_login(admin)
    assert f'href="{editar}">Oiti</a>' in client.get(lista).content.decode()
    resposta = client.get(editar)
    assert f"{MODAL} open>" in resposta.content.decode()
    assert resposta.context["cadastro"]["nome_popular"].value() == "Oiti"
    resposta = client.post(editar, dados, follow=True)
    assert resposta.redirect_chain == [(lista, 302)]
    especie.refresh_from_db()
    assert especie.nome_popular == "Oitizeiro"
    assert f'href="{editar}">Oitizeiro</a>' in resposta.content.decode()


def test_filtros_botanicos_e_formulario_na_listagem(client, admin):
    especie = Especie.objects.create(
        nome_popular="Oiti",
        nome_cientifico="Licania tomentosa",
        familia_botanica="Chrysobalanaceae",
        nativa=True,
    )
    Especie.objects.create(
        nome_popular="Outra", nome_cientifico="Outra espécie", ativo=False
    )
    client.force_login(admin)
    url = reverse("gestao-especies")
    for busca in ("oiti", "tomentosa", "chrysobalanaceae"):
        resposta = client.get(
            url, {"busca": busca, "origem": "nativa", "situacao": "ativa"}
        )
        assert list(resposta.context["pagina"]) == [especie]
    resposta = client.get(
        url, {"cadastro": "1", "origem": "indefinida", "situacao": "inativa"}
    )
    assert resposta.context["pagina"][0].nome_popular == "Outra"
    assert f"{MODAL} open>" in resposta.content.decode()
