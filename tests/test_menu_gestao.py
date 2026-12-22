import pytest
from django.templatetags.static import static
from django.urls import reverse
from pytest_django.asserts import assertContains, assertTemplateUsed

from tests.factories import ArvoreFactory


@pytest.mark.django_db
def test_rodape_compartilhado_no_portal_e_na_gestao(client, admin):
    def conferir(rota):
        resposta = client.get(reverse(rota))
        assertTemplateUsed(resposta, "portal/rodape.html", count=1)
        assertContains(resposta, static("portal/rodape.css"), count=1)
        assertContains(
            resposta, "DTI - DEPARTAMENTO DE TECNOLOGIA DA INFORMAÇÃO", count=1
        )

    for rota in ("catalogo-publico", "conta-login", "login-revisao"):
        conferir(rota)
    client.force_login(admin)
    for rota in (
        "painel-equipe",
        "configuracoes-usuarios",
        "fila-equipe",
        "pendencias-legado",
    ):
        conferir(rota)


@pytest.mark.django_db
def test_grupos_recolhiveis_nas_paginas_de_gestao(client, admin, tecnico):
    arvore = ArvoreFactory.create()
    paginas = (
        ("painel-equipe", ()),
        ("listar-bairros", ()),
        ("cadastrar-bairro", ()),
        ("listar-arvores", ()),
        ("nova-arvore", ()),
        ("editar-arvore", (arvore.uuid,)),
        ("nova-intervencao", (arvore.uuid,)),
        ("gestao-especies", ()),
        ("editar-especie", (arvore.especie.uuid,)),
        ("fila-equipe", ()),
    )
    for usuario in (admin, tecnico):
        client.force_login(usuario)
        for rota, argumentos in paginas:
            resposta = client.get(reverse(rota, args=argumentos))
            if usuario == tecnico and rota in {
                "listar-bairros",
                "cadastrar-bairro",
                "editar-especie",
            }:
                assert resposta.status_code == 403
                continue
            assert resposta.status_code == 200, rota
            html = resposta.content.decode()
            assert "<summary>Gestão de árvores</summary>" in html, rota
            assert (
                "<summary>Gestão de bairros</summary>" in html
            ) == usuario.is_superuser
