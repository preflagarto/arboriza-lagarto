import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from catalogos.models import Bairro

pytestmark = pytest.mark.django_db


def importar(client, conteudo):
    return client.post(
        reverse("cadastrar-bairro"),
        {
            "acao": "importar",
            "arquivo": SimpleUploadedFile("bairros.csv", conteudo.encode("utf-8-sig")),
        },
        follow=True,
    )


def test_importacao_atomica_e_filtros(client, admin):
    client.force_login(admin)
    resposta = importar(client, "nome;tipo_localidade\nCentro;BAIRRO\nVila;POVOADO")
    assert "Bairros cadastrados: 2" in resposta.content.decode()
    resposta = importar(client, "nome\nNovo\nCentro")
    assert "Linha 3" in resposta.content.decode()
    assert not Bairro.objects.filter(nome="Novo").exists()
    vila = Bairro.objects.get(nome="Vila")
    assert vila.tipo_localidade == "POVOADO"
    resposta = client.get(
        reverse("listar-bairros"), {"nome": "il", "bairro": vila.uuid}
    )
    assert list(resposta.context["pagina"]) == [vila]
    resposta = client.get(
        reverse("listar-bairros"), {"nome": "Centro", "bairro": vila.uuid}
    )
    assert not list(resposta.context["pagina"])


def test_cadastro_individual_e_acesso(client, tecnico, admin):
    client.force_login(tecnico)
    assert client.get(reverse("listar-bairros")).status_code == 403
    assert client.post(reverse("cadastrar-bairro")).status_code == 403
    client.force_login(admin)
    resposta = client.post(
        reverse("cadastrar-bairro"),
        {
            "nome": "Novo bairro",
            "tipo_localidade": "BAIRRO",
            "ativo": "on",
        },
    )
    assert resposta.url == reverse("listar-bairros")
    assert Bairro.objects.get(nome="Novo bairro").ativo


def test_filtrar_localidades_por_situacao(client, admin):
    ativo = Bairro.objects.create(nome="Vila Nova")
    inativo = Bairro.objects.create(nome="Vila Antiga", ativo=False)
    client.force_login(admin)
    for situacao, esperado in (("ativo", ativo), ("inativo", inativo)):
        resposta = client.get(
            reverse("listar-bairros"), {"nome": "Vila", "situacao": situacao}
        )
        assert list(resposta.context["pagina"]) == [esperado]
        assert 'aria-current="true"' in resposta.content.decode()
