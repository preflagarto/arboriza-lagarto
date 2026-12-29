"""Contraste, mensagens, erros de formulário, textos alternativos e indicadores."""

import re
from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from pytest_django.asserts import assertContains, assertNotContains

from catalogos.models import CondicaoFitossanitaria
from inventario.models import Estado, FotoArvore
from inventario.selectors import (
    legenda_fitossanitaria,
    painel_transparencia,
    resumo_portal,
)
from inventario.services import gravar_arvore, registrar_intervencao
from participacao.models import Comentario, Denuncia, FotoDenuncia
from participacao.services import abrir_denuncia
from tests.factories import (
    ArvoreFactory,
    BairroFactory,
    CategoriaFactory,
    DenunciaFactory,
    EspecieFactory,
    FotoArvoreFactory,
)

pytestmark = pytest.mark.django_db

SENHA = "Inicial!742-Forte"
CADASTRO = {
    "nome_completo": "Ana Souza",
    "email": "ana@example.org",
    "telefone": "79911112222",
    "cpf": "529.982.247-25",
    "senha": SENHA,
    "aceite": "on",
}


def imagem(nome="copa.png"):
    buffer = BytesIO()
    Image.new("RGB", (40, 30), "green").save(buffer, "PNG")
    return SimpleUploadedFile(nome, buffer.getvalue(), "image/png")


@pytest.mark.parametrize("rota", ["catalogo-publico", "conta-login", "painel-equipe"])
def test_alto_contraste_disponivel_em_todas_as_estruturas(client, tecnico, rota):
    if rota == "painel-equipe":
        client.force_login(tecnico)
    resposta = client.get(reverse(rota))
    assertContains(resposta, "data-alternar-contraste", count=1)
    assertContains(resposta, "portal/contraste.js")
    assertContains(resposta, "portal/alto-contraste.css")


def test_vlibras_somente_fora_da_gestao(client, tecnico):
    widget = "https://vlibras.gov.br/app/vlibras-plugin.js"
    assertContains(client.get(reverse("catalogo-publico")), widget)
    assertContains(client.get(reverse("catalogo-legado")), widget)
    assertNotContains(client.get("/exportar-catalogo"), widget)
    client.force_login(tecnico)
    assertNotContains(client.get(reverse("painel-equipe")), widget)


def test_trilha_informa_nivel_anterior(client, tecnico):
    assertNotContains(client.get(reverse("catalogo-publico")), "Você está em")
    assertContains(client.get(reverse("mapa")), 'aria-label="Você está em"')
    client.force_login(tecnico)
    resposta = client.get(reverse("nova-arvore"))
    assertContains(resposta, f'<li><a href="{reverse("listar-arvores")}">Árvores</a>')


@pytest.mark.parametrize("rota", ["privacidade", "legislacao"])
def test_paginas_informativas_sao_publicas(client, rota):
    resposta = client.get(reverse(rota))
    assertContains(resposta, "guia-portal")
    assertContains(resposta, f'href="{reverse(rota)}" aria-current="page"')


def test_cadastro_aceita_cpf_formatado_e_confirma(client):
    resposta = client.post(reverse("cadastrar-cidadao"), CADASTRO, follow=True)
    assertContains(resposta, "Conta criada.")
    formulario = client.get(reverse("cadastrar-cidadao"))
    for trecho in (
        'autocomplete="name"',
        'autocomplete="email"',
        'autocomplete="tel"',
        'autocomplete="new-password"',
        'inputmode="numeric"',
        "(obrigatório)",
        reverse("privacidade"),
    ):
        assertContains(formulario, trecho)


@pytest.mark.parametrize(
    "campo,valor", [("cpf", "111.111.111-11"), ("senha", "123"), ("email", "ana@")]
)
def test_erros_de_cadastro_ficam_no_campo_e_no_resumo(client, campo, valor):
    resposta = client.post(reverse("cadastrar-cidadao"), {**CADASTRO, campo: valor})
    form = resposta.context["form"]
    assert list(form.errors) == [campo]
    assertContains(resposta, 'role="alert"', count=1)
    assertContains(resposta, f'<a href="#id_{campo}">')
    assertContains(resposta, f'id="id_{campo}_error"')


def test_senha_atual_incorreta_indica_o_campo(client, cidadao):
    client.force_login(cidadao)
    resposta = client.post(
        reverse("minha-conta"), {"telefone": "79900000000", "senha_atual": "errada"}
    )
    assert list(resposta.context["form"].errors) == ["senha_atual"]


def test_login_explica_denuncia_e_conserva_destino(client):
    destino = reverse("denunciar")
    resposta = client.get(destino, follow=True)
    assertContains(resposta, "Para registrar uma denúncia, entre com sua conta")
    cadastro = f"{reverse('cadastrar-cidadao')}?next=%2Fdenuncias%2Fnova%2F"
    assertContains(resposta, cadastro)
    assert client.post(cadastro, CADASTRO).url == (
        f"{reverse('conta-login')}?next=%2Fdenuncias%2Fnova%2F"
    )


def test_denuncia_confirma_com_protocolo(client, cidadao):
    arvore = ArvoreFactory.create()
    client.force_login(cidadao)
    resposta = client.post(
        f"{reverse('denunciar')}?arvore={arvore.uuid}",
        {
            "categoria": CategoriaFactory.create().uuid,
            "descricao": "Galho quebrado",
            "fotos": [imagem("uma.png"), imagem("duas.png")],
            "descricoes": ["Galho caído sobre a calçada", ""],
        },
        follow=True,
    )
    denuncia = Denuncia.objects.get()
    assert resposta.redirect_chain[-1][0] == reverse(
        "consulta-denuncia", args=[denuncia.uuid]
    )
    assertContains(resposta, f"Seu protocolo é {denuncia.protocolo}.")
    assert set(
        FotoDenuncia.objects.order_by("pk").values_list("texto_alternativo", flat=True)
    ) == {
        "Galho caído sobre a calçada",
        f"Fotografia da denúncia {denuncia.protocolo}",
    }


def test_denuncia_sem_arvore_exige_local_em_cada_campo(client, cidadao):
    client.force_login(cidadao)
    resposta = client.post(
        reverse("denunciar"),
        {"categoria": CategoriaFactory.create().uuid, "descricao": "Galho"},
    )
    campos = {"bairro", "latitude", "longitude"}
    assert set(resposta.context["form"].errors) == campos
    with pytest.raises(ValidationError) as erro:
        abrir_denuncia(
            autor=cidadao,
            descricao="Galho",
            categoria=CategoriaFactory.create().uuid,
            latitude=Decimal("-10.9"),
        )
    assert set(erro.value.message_dict) == {"bairro", "longitude"}


def test_equipe_recebe_explicacao_ao_tentar_denunciar(client, tecnico):
    client.force_login(tecnico)
    resposta = client.get(reverse("denunciar"))
    assertContains(resposta, "conta de cidadão", status_code=403)
    assertContains(resposta, reverse("fila-equipe"), status_code=403)
    inicio = client.get(reverse("catalogo-publico"))
    assert f'href="{reverse("denunciar")}" class="site-nav__link"' not in (
        inicio.content.decode()
    )


def test_exclusao_de_comentario_pede_confirmacao(client, cidadao):
    arvore = ArvoreFactory.create()
    item = Comentario.objects.create(
        cidadao=cidadao.cidadao, arvore=arvore, texto="Copa bonita"
    )
    client.force_login(cidadao)
    url = reverse("escrever-comentario", args=[arvore.uuid])
    dados = {"comentario": item.uuid, "excluir": "1"}
    assertContains(client.post(url, dados), "Excluir este comentário?")
    item.refresh_from_db()
    assert not item.excluido_pelo_autor
    resposta = client.post(url, {**dados, "confirmar": "1"}, follow=True)
    assertContains(resposta, "Comentário excluído.")
    item.refresh_from_db()
    assert item.excluido_pelo_autor


def test_comentario_vazio_recebe_pagina_do_portal(client, cidadao):
    arvore = ArvoreFactory.create()
    client.force_login(cidadao)
    url = reverse("escrever-comentario", args=[arvore.uuid])
    resposta = client.post(url, {"texto": " "})
    assertContains(resposta, "O comentário precisa conter texto.", status_code=400)
    assertContains(resposta, "Voltar aos comentários", status_code=400)


def test_paginas_de_erro_em_portugues(client):
    inexistente = client.get("/endereco-inexistente/")
    assertContains(inexistente, "Página não encontrada", status_code=404)
    protegido = Client(enforce_csrf_checks=True)
    resposta = protegido.post(reverse("conta-login"), {"username": "a"})
    assertContains(resposta, "O formulário expirou", status_code=403)


def test_falha_interna_usa_pagina_independente(client, mocker):
    mocker.patch("inventario.portal.filtros_visuais", side_effect=RuntimeError)
    client.raise_request_exception = False
    resposta = client.get(reverse("mapa"))
    assertContains(resposta, "Erro no sistema", status_code=500)


def test_legenda_tem_simbolo_unico_para_condicoes_adicionais(client):
    CondicaoFitossanitaria.objects.create(codigo="INFESTADA", nome="Infestada")
    CondicaoFitossanitaria.objects.create(codigo="PODADA", nome="Podada")
    legenda = legenda_fitossanitaria()
    simbolos = [condicao.simbolo for condicao in legenda]
    assert len(legenda) == 6 and len(set(simbolos)) == 6
    assertContains(client.get(reverse("mapa")), 'data-estado="INFESTADA"')


def test_percentual_de_saudaveis_ignora_suprimidas(client):
    ArvoreFactory.create(estado_fitossanitario=Estado.SAUDAVEL)
    ArvoreFactory.create(estado_fitossanitario=Estado.RISCO_DE_QUEDA)
    ArvoreFactory.create(estado_fitossanitario=Estado.SUPRIMIDA)
    resumo = resumo_portal()
    assert resumo["total"] == 3 and resumo["percentual_saudaveis"] == 50
    painel = painel_transparencia(None, timezone.localdate())
    assert painel["em_pe"] == 2
    percentuais = {e["valor"]: e["percentual"] for e in painel["estados"]}
    assert percentuais[Estado.SAUDAVEL] == 50 and percentuais[Estado.SUPRIMIDA] == 0
    assertContains(client.get(reverse("transparencia")), "Entre as árvores em pé")


def test_descricoes_das_fotos_da_arvore(client, tecnico):
    arvore = ArvoreFactory.create()
    atual = FotoArvoreFactory.create(arvore=arvore, texto_alternativo="Ipê · LAG")
    outra = FotoArvoreFactory.create(texto_alternativo="Foto de outra árvore")
    gravar_arvore(
        autor=tecnico,
        uuid=arvore.uuid,
        dados={},
        fotos=(imagem(),),
        descricoes=("  Copa florida  ",),
        textos_fotos={atual.uuid: "Tronco com placa", outra.uuid: "Alterada"},
    )
    atual.refresh_from_db()
    outra.refresh_from_db()
    assert atual.texto_alternativo == "Tronco com placa"
    assert outra.texto_alternativo == "Foto de outra árvore"
    assert arvore.fotos.filter(texto_alternativo="Copa florida").count() == 1

    intervencao = registrar_intervencao(
        autor=tecnico,
        arvore_uuid=arvore.uuid,
        data_intervencao=date(2026, 2, 1),
        tipo_acao="PODA",
        estado_resultante="SAUDAVEL",
        parecer_tecnico="Galho seco",
        fotos=(imagem(),),
    )
    foto = intervencao.fotos.get()
    assert foto.texto_alternativo == f"Poda na árvore {arvore.codigo_identificador}"
    client.force_login(tecnico)
    editar = client.get(reverse("editar-arvore", args=[arvore.uuid]))
    assertContains(editar, f'name="descricao-{atual.uuid}"')


def test_descricao_longa_desfaz_a_edicao(tecnico):
    arvore = ArvoreFactory.create()
    endereco = arvore.endereco_referencia
    with pytest.raises(ValidationError, match="255"):
        gravar_arvore(
            autor=tecnico,
            uuid=arvore.uuid,
            dados={"endereco_referencia": "Outro endereço"},
            fotos=(imagem(),),
            descricoes=("a" * 256,),
        )
    arvore.refresh_from_db()
    assert arvore.endereco_referencia == endereco
    assert not FotoArvore.objects.filter(arvore=arvore).exists()


def test_fila_filtra_pelo_codigo_da_arvore(client, tecnico):
    arvore = ArvoreFactory.create()
    denuncia = DenunciaFactory.create(
        arvore=arvore, bairro=arvore.bairro, latitude=None, longitude=None
    )
    outra = DenunciaFactory.create()
    client.force_login(tecnico)
    url = reverse("fila-equipe")
    for valor in (arvore.codigo_identificador.lower(), str(arvore.uuid)):
        resposta = client.get(url, {"arvore": valor})
        assertContains(resposta, denuncia.protocolo)
        assertNotContains(resposta, outra.protocolo)
    invalida = client.get(url, {"arvore": "LAG-999999"})
    assertContains(invalida, "Nenhuma árvore tem este código", status_code=400)
    assertContains(client.get(url), 'type="date"')


def test_denuncia_da_equipe_usa_a_estrutura_de_gestao(client, tecnico, cidadao):
    denuncia = DenunciaFactory.create(cidadao=cidadao.cidadao)
    url = reverse("consulta-denuncia", args=[denuncia.uuid])
    client.force_login(tecnico)
    assertContains(client.get(url), 'id="navegacao-gestao"')
    resposta = client.post(
        url, {"status_novo": "EM_ANALISE", "parecer_tecnico": "Visto"}, follow=True
    )
    assertContains(resposta, "Parecer registrado.")
    client.force_login(cidadao)
    assertNotContains(client.get(url), 'id="navegacao-gestao"')


def test_resultados_do_catalogo_tem_resumo_e_links_unicos(client):
    arvores = [ArvoreFactory.create(), ArvoreFactory.create()]
    html = client.get(reverse("catalogo-publico")).content.decode()
    assert 'data-resumo="2 árvores na lista. Página 1 de 1."' in html
    assert 'id="aviso-atualizacao"' in html
    fichas = [
        re.sub(r"<[^>]+>", "", link)
        for link in re.findall(r"<a [^>]*>Ver ficha.*?</a>", html)
    ]
    assert len(fichas) == len(set(fichas)) == len(arvores)


@pytest.mark.parametrize(
    "rota",
    ["listar-arvores", "listar-bairros", "gestao-especies", "configuracoes-usuarios"],
)
def test_tabelas_tem_legenda_e_cabecalhos(client, admin, rota):
    ArvoreFactory.create(especie=EspecieFactory.create(), bairro=BairroFactory.create())
    client.force_login(admin)
    html = client.get(reverse(rota)).content.decode()
    assert '<caption class="sr-only">' in html
    assert "<th>" not in html and '<th scope="row">' in html
