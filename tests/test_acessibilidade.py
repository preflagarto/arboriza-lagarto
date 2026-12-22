import pytest
from django.urls import reverse
from pytest_django.asserts import assertContains


def test_pagina_de_acessibilidade_e_mapa_do_site_sao_publicos(client):
    acessibilidade = reverse("acessibilidade")
    mapa_do_site = reverse("mapa-do-site")
    declaracao = client.get(acessibilidade)
    assertContains(declaracao, "<h1>Acessibilidade</h1>")
    assertContains(declaracao, 'id="atalhos-de-teclado"')
    assertContains(declaracao, f'href="{acessibilidade}#atalhos-de-teclado"')
    assertContains(declaracao, 'href="mailto:ouvidoria@lagarto.se.gov.br"')
    assertContains(declaracao, 'href="tel:+557936319600"')
    assertContains(declaracao, f'href="{mapa_do_site}"')

    mapa = client.get(mapa_do_site)
    assertContains(mapa, "<h1>Mapa do site</h1>")
    assertContains(mapa, f'href="{mapa_do_site}" aria-current="page"')
    for rota in (
        "catalogo-publico",
        "mapa",
        "transparencia",
        "denunciar",
        "conta-login",
    ):
        assertContains(mapa, f'href="{reverse(rota)}"')


@pytest.mark.django_db
@pytest.mark.parametrize(
    "rota", ["catalogo-publico", "mapa", "transparencia", "conta-login"]
)
def test_atalhos_usam_destinos_reais_e_menu_anuncia_pagina_atual(client, rota):
    resposta = client.get(reverse(rota))
    catalogo = reverse("catalogo-publico")
    busca = (
        "#id_busca" if rota in {"catalogo-publico", "mapa"} else f"{catalogo}#id_busca"
    )
    menu = f"{catalogo}#menu-principal" if rota == "conta-login" else "#menu-principal"

    assertContains(resposta, 'href="#conteudo" accesskey="1"')
    assertContains(resposta, f'href="{menu}" accesskey="2"')
    assertContains(resposta, f'href="{busca}" accesskey="3"')
    assertContains(resposta, 'href="#rodape" accesskey="4"')
    assertContains(resposta, 'id="conteudo" tabindex="-1"')
    assertContains(resposta, 'id="rodape"')
    assertContains(resposta, "#universal-access")
    if busca.startswith("#"):
        assertContains(resposta, 'id="id_busca"')
    if menu.startswith("#"):
        assertContains(resposta, 'id="menu-principal" tabindex="-1"')
        assertContains(resposta, 'class="site-nav__link" aria-current="page"', count=1)
        assertContains(
            resposta,
            f'href="{reverse(rota)}" class="site-nav__link" aria-current="page"',
        )
