import pytest
from django.urls import reverse

from tests.factories import ArvoreFactory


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
