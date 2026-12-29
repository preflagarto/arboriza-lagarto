import base64
import hashlib
import io
import json
import runpy
import shutil
import sqlite3
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.urls import reverse
from PIL import Image

from auditoria.models import AcaoAuditoria, LogAuditoria
from identidade.models import Perfil, Usuario
from inventario.models import Arvore, FotoArvore
from legado.models import FichaLegada, FotoLegada, Situacao
from tests.factories import (
    ArvoreFactory,
    BairroFactory,
    CidadaoFactory,
    EspecieFactory,
    ServidorFactory,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def copia(tmp_path, monkeypatch):
    instalacao = tmp_path / "instalacao-flask"
    monkeypatch.setenv("ARBORIZA_DATA_DIR", str(instalacao))
    modulo = runpy.run_path(str(Path(__file__).parents[1] / "app.py"))
    app = modulo["app"]
    with app.test_client() as painel:
        with painel.session_transaction() as sessao:
            sessao["csrf_token"] = "teste"
        dados = {
            "csrf_token": "teste",
            "nome_comum": "Ipê",
            "nome_cientifico": "Handroanthus alba",
            "caracteristicas": "Ficha <original>",
        }
        dados_com_fotos: dict[str, object] = dict(dados)
        for tipo, cor in [
            ("foto_arvore", "green"),
            ("foto_fruto", "yellow"),
            ("foto_folha", "lime"),
        ]:
            imagem = io.BytesIO()
            Image.new("RGB", (24, 18), cor).save(imagem, "PNG")
            imagem.seek(0)
            dados_com_fotos[tipo] = (imagem, "campo.png")
        assert painel.post("/arvores/nova", data=dados_com_fotos).status_code == 302
        assert (
            painel.post(
                "/arvores/nova", data={**dados, "nome_comum": "Outro ipê"}
            ).status_code
            == 302
        )
    pasta = tmp_path / "cópia do catálogo"
    pasta.mkdir()
    shutil.copy2(instalacao / "arvores.db", pasta / "arvores.db")
    shutil.copytree(instalacao / "uploads", pasta / "uploads")
    with sqlite3.connect(pasta / "arvores.db") as db:
        db.execute(
            "UPDATE arvores SET foto_arvore='ausente.webp', foto_folha='../segredo' WHERE id=2"
        )
    return pasta


def importar(pasta, *args):
    saida = io.StringIO()
    call_command("importar_catalogo", str(pasta), *args, stdout=saida)
    return [json.loads(linha) for linha in saida.getvalue().splitlines()]


@pytest.fixture
def tecnico():
    admin = Usuario.objects.create_superuser(
        "admin@example.org", nome_completo="Admin", servidor=ServidorFactory.build()
    )
    return Usuario.objects.create_user(
        "tec@example.org",
        nome_completo="Técnico",
        perfil=Perfil.TECNICO,
        autor=admin,
        servidor=ServidorFactory.build(),
    )


def test_simulacao_reexecucao_e_inventario(copia):
    banco = copia / "arvores.db"
    digest = hashlib.sha256(banco.read_bytes()).digest()
    primeiro, segundo, resumo = importar(copia, "--simular")
    assert not FichaLegada.objects.exists() and not FotoLegada.objects.exists()
    assert resumo["resultados"] == {"simulada": 2}
    assert primeiro["possiveis_duplicatas"] == [2]
    assert "familia" in segundo["campos_ausentes"]
    assert segundo["problemas_fotos"] == {
        "foto_arvore": "arquivo ausente",
        "foto_folha": "caminho inseguro",
    }
    assert importar(copia)[-1]["resultados"] == {"importada": 2}
    fotos = list(FotoLegada.objects.order_by("tipo").values_list("uuid", "sha256"))
    assert len(fotos) == 3
    assert importar(copia)[-1]["resultados"] == {"inalterada": 2}
    assert (
        list(FotoLegada.objects.order_by("tipo").values_list("uuid", "sha256")) == fotos
    )
    assert hashlib.sha256(banco.read_bytes()).digest() == digest
    with sqlite3.connect(banco) as db:
        db.row_factory = sqlite3.Row
        linha = dict(db.execute("SELECT * FROM arvores WHERE id=1").fetchone())
    ficha = FichaLegada.objects.get(id_origem=1)
    assert ficha.dados == linha and ficha.revisor_id is None
    assert not Arvore.objects.exists()
    # Corrigir a cópia antes da revisão atualiza pelo mesmo ID e conserva fotos já recuperadas.
    (copia / "uploads" / linha["foto_arvore"]).unlink()
    with sqlite3.connect(banco) as db:
        db.execute("UPDATE arvores SET uso='Sombra' WHERE id=1")
        db.execute("DELETE FROM arvores WHERE id=2")
    ultimo = importar(copia)
    assert ultimo[-1]["ids_ausentes_na_copia"] == [2]
    ficha.refresh_from_db()
    assert ficha.dados["uso"] == "Sombra" and ficha.fotos.count() == 3
    assert FichaLegada.objects.count() == 2


class RecursosHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.imagens = []

    def handle_starttag(self, tag, attrs):
        atributos = dict(attrs)
        if tag == "a":
            self.links.append(atributos["href"])
        elif tag == "img" and "src" in atributos:
            self.imagens.append(atributos["src"])
        elif tag in ("script", "link"):
            assert "src" not in atributos and "href" not in atributos


def test_revisao_publicacao_e_exportacao_offline(copia, tecnico, client, tmp_path):
    importar(copia)
    fila = reverse("fila-revisao")
    assert client.get(fila).status_code == 403
    ficha = FichaLegada.objects.get(id_origem=1)
    antiga = "/catalogo/arvore/1"
    assert client.get(antiga).status_code == 200
    revisao = reverse("revisar-ficha", args=[ficha.uuid])
    dados = {
        "situacao": Situacao.PUBLICADA,
        "especie": str(EspecieFactory.create().uuid),
        "bairro": str(BairroFactory.create().uuid),
        "porte_estimado": "MEDIO",
        "estado_fitossanitario": "SAUDAVEL",
        "endereco_referencia": "Praça da Matriz",
        "latitude": "-10.913000",
        "longitude": "-37.671000",
        "foto_confirmada": "foto_arvore",
        "foto_sha256": ficha.fotos.get(tipo="foto_arvore").sha256,
    }
    cidadao = Usuario.objects.create_user(
        "cid@example.org", nome_completo="Cidadão", cidadao=CidadaoFactory.build()
    )
    client.force_login(cidadao)
    assert client.post(revisao, dados).status_code == 403
    client.force_login(tecnico)
    item = client.get(fila, {"situacao": "PENDENTE"}).json()["results"][0]
    assert len(item["fotos"]) == 3 and item["fotos"][0]["url"]
    assert client.post(revisao, {**dados, "foto_sha256": "0" * 64}).status_code == 400
    assert client.post(revisao, {**dados, "latitude": "91"}).status_code == 400
    assert client.post(revisao, {**dados, "endereco_referencia": ""}).status_code == 400
    assert not Arvore.objects.exists()
    existente = ArvoreFactory.create()
    assert (
        client.post(
            revisao,
            {**dados, "latitude": existente.latitude, "longitude": existente.longitude},
        ).status_code
        == 400
    )
    resposta = client.post(revisao, dados)
    assert resposta.status_code == 200
    url = resposta.json()["url"]
    assert client.post(revisao, dados).status_code == 400
    ficha.refresh_from_db()
    assert ficha.revisor_id == tecnico.servidor_id and ficha.revisada_em
    assert (
        ficha.arvore and ficha.arvore.codigo_identificador == resposta.json()["codigo"]
    )
    assert (
        FotoArvore.objects.count() == 3
        and FotoArvore.objects.get(principal=True).url_arquivo
    )
    assert (
        LogAuditoria.objects.get(tipo_acao=AcaoAuditoria.REVISAO_LEGADO).servidor_id
        == tecnico.servidor_id
    )
    with sqlite3.connect(copia / "arvores.db") as db:
        db.execute("UPDATE arvores SET nome_comum='Outra origem' WHERE id=1")
    assert importar(copia)[0]["resultado"] == "divergente após revisão"
    shutil.rmtree(copia)  # Os downloads a seguir dependem apenas do banco Django.
    client.logout()
    for rota in (antiga, "/arvores/1/visualizar", "/arvore-0001.html"):
        assert client.get(rota).headers["Location"] == url
    pagina = client.get(url).content.decode()
    assert "Praça da Matriz" in pagina and "Ficha &lt;original&gt;" in pagina
    assert ficha.arvore.codigo_identificador in pagina and "Outra origem" not in pagina
    foto = ficha.fotos.get(tipo="foto_arvore")
    assert client.get("/arquivos/" + foto.caminho).content == bytes(foto.conteudo)
    assert client.get("/catalogo").status_code == 200
    assert client.get("/catalogo/arvore/2").status_code == 200
    assert client.get("/catalogo/arvore/9999").status_code == 404
    pasta = tmp_path / "offline"
    for rota in ("/baixar-todos-html", "/exportar-todas"):
        with ZipFile(
            io.BytesIO(b"".join(client.get(rota).streaming_content))
        ) as zipado:
            assert sorted(zipado.namelist()) == [
                "arvore-0001.html",
                "arvore-0002.html",
                "index.html",
            ]
            zipado.extractall(pasta)
    assert (pasta / "index.html").read_bytes() == client.get(
        "/exportar-catalogo"
    ).content
    assert (pasta / "arvore-0001.html").read_bytes() == client.get(
        "/arvores/1/exportar"
    ).content
    for pagina_offline in pasta.iterdir():
        recursos = RecursosHTML()
        recursos.feed(pagina_offline.read_text())
        if pagina_offline.name == "index.html":
            fichas = {link for link in recursos.links if not link.startswith("#")}
            assert fichas == {"arvore-0001.html", "arvore-0002.html"}
        else:
            assert "index.html" in recursos.links
        assert recursos.imagens and all(
            src.startswith("data:image/") for src in recursos.imagens
        )
        assert all(
            href.startswith("#") or (pasta / href).is_file() for href in recursos.links
        )
    assert (
        base64.b64encode(bytes(foto.conteudo))
        in (pasta / "arvore-0001.html").read_bytes()
    )


def test_ficha_de_especie_e_foto_ausente(copia, tecnico, client):
    importar(copia)
    ficha = FichaLegada.objects.get(id_origem=2)
    especie = EspecieFactory.create()
    url = reverse("revisar-ficha", args=[ficha.uuid])
    client.force_login(tecnico)
    dados = {
        "situacao": "PUBLICADA",
        "especie": especie.uuid,
        "latitude": 1,
        "longitude": 2,
        "bairro": BairroFactory.create().uuid,
    }
    assert client.post(url, dados).status_code == 400
    assert (
        client.post(url, {"situacao": "ESPECIE", "especie": especie.uuid}).status_code
        == 200
    )
    ficha.refresh_from_db()
    assert ficha.especie == especie and ficha.situacao == Situacao.ESPECIE
    assert ficha.revisor_id == tecnico.servidor_id and not Arvore.objects.exists()
    assert client.get("/catalogo/arvore/2").status_code == 200


def test_falha_de_auditoria_desfaz_publicacao(copia, tecnico, client, monkeypatch):
    importar(copia)
    ficha = FichaLegada.objects.get(id_origem=1)

    def falhar(**kwargs):
        raise IntegrityError("falha no log")

    monkeypatch.setattr("legado.services.registrar_acao", falhar)
    client.force_login(tecnico)
    with pytest.raises(IntegrityError):
        client.post(
            reverse("revisar-ficha", args=[ficha.uuid]),
            {
                "situacao": "PUBLICADA",
                "especie": EspecieFactory.create().uuid,
                "bairro": BairroFactory.create().uuid,
                "porte_estimado": "MEDIO",
                "estado_fitossanitario": "SAUDAVEL",
                "endereco_referencia": "Praça",
                "latitude": 1,
                "longitude": 2,
                "foto_confirmada": "foto_arvore",
                "foto_sha256": ficha.fotos.get(tipo="foto_arvore").sha256,
            },
        )
    ficha.refresh_from_db()
    assert ficha.situacao == Situacao.PENDENTE and ficha.fotos.count() == 3
    assert not Arvore.objects.exists() and not FotoArvore.objects.exists()


def test_simulacao_nao_cria_sqlite_quando_origem_ausente(tmp_path):
    with pytest.raises(CommandError, match="arvores.db"):
        importar(tmp_path, "--simular")
    assert not (tmp_path / "arvores.db").exists()


def test_importacao_retomada_apos_falha_na_midia(copia, monkeypatch):
    gravar = FotoLegada.objects.update_or_create

    def falhar_na_segunda_foto(**campos):
        if campos["tipo"] == "foto_fruto":
            raise IntegrityError("falha no armazenamento")
        return gravar(**campos)

    with monkeypatch.context() as contexto:
        contexto.setattr(FotoLegada.objects, "update_or_create", falhar_na_segunda_foto)
        with pytest.raises(IntegrityError):
            importar(copia)
    assert not FichaLegada.objects.exists() and not FotoLegada.objects.exists()
    assert importar(copia)[-1]["resultados"] == {"importada": 2}
    assert FotoLegada.objects.count() == 3


def test_revisao_pelo_navegador(copia, tecnico, client):
    importar(copia)
    fila = reverse("pendencias-legado")
    assert client.get(fila).status_code == 302
    tecnico.set_password("senha-local-forte")
    tecnico.save(update_fields=["password"])
    resposta = client.post(
        reverse("login-revisao"),
        {"username": tecnico.email, "password": "senha-local-forte"},
        follow=True,
    )
    assert "Fichas pendentes de revisão" in resposta.content.decode()
    ficha = FichaLegada.objects.get(id_origem=1)
    url = reverse("revisao-web", args=[ficha.uuid])
    especie = EspecieFactory.create()
    assert especie.nome_cientifico in client.get(url).content.decode()
    assert (
        client.post(url, {"situacao": "PUBLICADA", "especie": especie.uuid}).status_code
        == 400
    )
    assert (
        client.post(url, {"situacao": "ESPECIE", "especie": especie.uuid}).headers[
            "Location"
        ]
        == fila
    )
    assert url not in client.get(fila).content.decode()
    assert client.post(reverse("logout-revisao")).status_code == 302
    assert client.get(url).status_code == 302
