import pytest
from django.urls import reverse

from inventario.models import Estado
from inventario.selectors import resumo_portal
from tests.factories import (
    ArvoreFactory,
    BairroFactory,
    DenunciaFactory,
    EspecieFactory,
    FotoArvoreFactory,
)

pytestmark = pytest.mark.django_db


def test_resumo_portal_agrega_metricas_reais():
    assert resumo_portal() == {
        "total": 0,
        "saudaveis": 0,
        "nativas": 0,
        "especies_com_nativa": 0,
        "total_especies": 0,
        "total_bairros": 0,
        "com_foto": 0,
        "percentual_saudaveis": 0,
        "percentual_nativas": 0,
        "bairros": [],
        "especies_destaque": [],
    }

    centro = BairroFactory.create(nome="Centro")
    novo = BairroFactory.create(nome="Jardim Campo Novo")
    nativa = EspecieFactory.create(
        nome_popular="Ipê-roxo",
        nome_cientifico="Handroanthus impetiginosus",
        nativa=True,
    )
    exotica = EspecieFactory.create(
        nome_popular="Mangueira",
        nome_cientifico="Mangifera indica",
        nativa=False,
    )
    a1 = ArvoreFactory.create(
        bairro=centro, especie=nativa, estado_fitossanitario=Estado.SAUDAVEL
    )
    a2 = ArvoreFactory.create(
        bairro=centro, especie=nativa, estado_fitossanitario=Estado.EM_TRATAMENTO
    )
    ArvoreFactory.create(
        bairro=novo, especie=exotica, estado_fitossanitario=Estado.RISCO_DE_QUEDA
    )
    FotoArvoreFactory.create(arvore=a1, principal=True, ativa=True)
    FotoArvoreFactory.create(arvore=a1, principal=False, ativa=True)
    FotoArvoreFactory.create(arvore=a2, principal=True, ativa=False)

    resumo = resumo_portal()
    assert resumo["total"] == 3
    assert resumo["com_foto"] == 1
    assert resumo["saudaveis"] == 1
    assert resumo["percentual_saudaveis"] == 33.3
    assert resumo["nativas"] == 2
    assert resumo["percentual_nativas"] == 66.7
    assert resumo["total_especies"] == 2
    assert resumo["total_bairros"] == 2
    assert resumo["bairros"] == [
        {"uuid": centro.uuid, "nome": "Centro", "total": 2, "percentual": 100},
        {"uuid": novo.uuid, "nome": "Jardim Campo Novo", "total": 1, "percentual": 50},
    ]
    assert [e["especie__nome_popular"] for e in resumo["especies_destaque"]] == [
        "Ipê-roxo",
        "Mangueira",
    ]


def test_homepage_renderiza_secoes_e_estados_vazios(client, tecnico):
    vazia = client.get(reverse("catalogo-publico"))
    assert vazia.status_code == 200
    html_vazio = vazia.content.decode()
    assert "Catálogo público das árvores de Lagarto" in html_vazio
    assert "Nenhuma árvore cadastrada" in html_vazio
    assert "portal/brasao_lagarto.webp" in html_vazio
    assert "portal/semdu_prefeitura.png" not in html_vazio

    bairro = BairroFactory.create(nome="Centro")
    especie = EspecieFactory.create(
        nome_popular="Craibeira",
        nome_cientifico="Tabebuia aurea",
        nativa=True,
    )
    arvore = ArvoreFactory.create(
        bairro=bairro,
        especie=especie,
        estado_fitossanitario=Estado.SAUDAVEL,
        endereco_referencia="Praça Filomeno Hora",
    )
    FotoArvoreFactory.create(arvore=arvore, principal=True, ativa=True)
    DenunciaFactory.create(status="CONCLUIDA")

    resposta = client.get(reverse("catalogo-publico"))
    assert resposta.status_code == 200
    html = resposta.content.decode()
    assert arvore.codigo_identificador in html
    assert 'id="mapa-interativo"' not in html
    assert f'href="{reverse("mapa")}?busca={arvore.codigo_identificador}"' in html
    assert "Craibeira" in html
    assert "Tabebuia aurea" in html
    assert "Praça Filomeno Hora" in html
    assert "Centro" in html
    assert "100,0%" in html or "100%" in html
    assert reverse("arvore-publica", args=[arvore.uuid]) in html

    sem_match = client.get(reverse("catalogo-publico"), {"busca": "inexistente-xyz"})
    assert sem_match.status_code == 200
    assert "Nenhuma árvore encontrada" in sem_match.content.decode()

    client.force_login(tecnico)
    equipe_html = client.get(reverse("catalogo-publico")).content.decode()
    assert reverse("nova-arvore") in equipe_html
    assert reverse("exportar-arvores") in equipe_html


def test_ficha_publica_identifica_apenas_o_exemplar_solicitado(client):
    nota = "Raízes próximas à calçada. " * 6 + "Vistoriar no próximo verão."
    arvores = [ArvoreFactory.create(observacoes=nota), ArvoreFactory.create()]
    catalogo = client.get(reverse("catalogo-publico")).content.decode()
    assert "Raízes próximas à calçada." in catalogo
    assert "Nenhuma observação registrada." in catalogo
    for arvore in arvores:
        resposta = client.get(reverse("arvore-publica", args=[arvore.uuid]))
        assert resposta.status_code == 200
        html = resposta.content.decode()
        assert f"<figcaption>{arvore.codigo_identificador}</figcaption>" in html
        assert reverse("qr-arvore", args=[arvore.uuid, "svg"]) in html
        assert reverse("editar-arvore", args=[arvore.uuid]) not in html
        assert sum(item.codigo_identificador in html for item in arvores) == 1
        assert (nota in html) == bool(arvore.observacoes)
        assert ("Nenhuma observação registrada." in html) == (not arvore.observacoes)


def test_mapa_publico_filtra_nativas_e_identifica_o_exemplar(client):
    nativa = ArvoreFactory.create(especie=EspecieFactory.create(nativa=True))
    ArvoreFactory.create(especie=EspecieFactory.create(nativa=False))
    filtros = {"nativas": "1"}
    mapa = client.get(reverse("mapa"), filtros)
    assert mapa.status_code == 200
    assert 'id="resumo-marcador"' in mapa.content.decode()
    pontos = client.get(reverse("pontos-mapa"), filtros).json()["features"]
    assert len(pontos) == 1
    dados = pontos[0]["properties"]
    assert dados["url"] == reverse("arvore-publica", args=[nativa.uuid])
    assert dados["cientifico"] == nativa.especie.nome_cientifico
    assert dados["bairro"] == nativa.bairro.nome
    assert dados["endereco"] == nativa.endereco_referencia
    assert list(
        client.get(reverse("catalogo-publico"), filtros).context["arvores"]
    ) == [nativa]


def test_busca_parcial_pagina_e_restauracao_do_catalogo(client):
    ArvoreFactory.create_batch(51)
    url = reverse("catalogo-publico")
    headers = {"HX-Target": "resultados"}
    parcial = client.get(url, {"page": 2}, headers=headers)
    assert parcial.status_code == 200
    assert len(parcial.context["arvores"]) == 1
    assert "Página 2 de 2" in parcial.content.decode()
    assert "resumo" not in parcial.context
    assert b"<html" not in parcial.content

    invalida = client.get(url, {"bairro": "x"}, headers=headers)
    assert invalida.status_code == 400
    assert "Parâmetros de filtro inválidos" in invalida.content.decode()

    headers["HX-History-Restore-Request"] = "true"
    pagina = client.get(url, headers=headers).content.decode()
    assert pagina.index('role="search"') < pagina.index('id="resultados"')
    assert pagina.index('id="resultados"') < pagina.index("Panorama municipal")


def test_transparencia_recorte_parcial_e_historico(client):
    from datetime import timedelta

    from django.utils import timezone

    from inventario.models import Arvore

    antiga, recente = ArvoreFactory.create_batch(2)
    Arvore.objects.filter(pk=antiga.pk).update(
        criado_em=timezone.now() - timedelta(days=100)
    )
    url = reverse("transparencia")
    headers = {"HX-Target": "painel-transparencia"}
    parcial = client.get(url, {"periodo": "90d"}, headers=headers)
    assert parcial.status_code == 200
    assert b"<html" not in parcial.content
    assert parcial.context["total"] == 1
    assert parcial.context["bairros"][0]["bairro__nome"] == recente.bairro.nome
    pagina = client.get(url, headers={**headers, "HX-History-Restore-Request": "true"})
    assert b"<html" in pagina.content
    assert pagina.context["total"] == 2
