"""Testes integrados do cadastro e da exportação HTML estática (sem login)."""
import importlib.util
import io
import zipfile
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ARBORIZA_DATA_DIR", str(tmp_path / "dados"))
    spec = importlib.util.spec_from_file_location("arboriza_local_test", Path(__file__).parents[1] / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config["TESTING"] = True
    with module.app.test_client() as browser:
        # O CSRF protege os POSTs, mas o painel não tem login.
        with browser.session_transaction() as user_session:
            user_session["csrf_token"] = "token-teste"
        yield browser, module


def fields():
    return {
        "csrf_token": "token-teste",
        "nome_comum": "Ipê-amarelo",
        "nome_cientifico": "Handroanthus sp.",
        "familia": "Bignoniaceae",
        "origem": "Brasil",
        "ocorrencia": "Sergipe",
        "porte": "Médio",
        "estagio_sucessional": "Pioneira",
        "caracteristicas": "Flores amarelas.",
        "fenologia": "Floração anual.",
        "uso": "Arborização urbana.",
    }


def photo():
    b = io.BytesIO()
    Image.new("RGB", (200, 180), "green").save(b, "PNG")
    b.seek(0)
    return b


def test_sem_login_e_botoes(client):
    browser, _ = client
    response = browser.get("/")
    assert response.status_code == 200
    assert b"semdu_prefeitura.png" not in response.data
    assert b"BAIXAR TODOS OS HTMLs" in response.data
    assert b"exportar-catalogo" in response.data
    assert browser.get("/arvores/nova").status_code == 200
    assert browser.get("/login").status_code == 404
    assert browser.get("/catalogo").status_code == 200


def test_exports_individuais_catalogo_e_lote(client):
    browser, _ = client
    data = fields()
    data["foto_arvore"] = (photo(), "arvore.png")
    response = browser.post("/arvores/nova", data=data, content_type="multipart/form-data")
    assert response.status_code == 302
    single = browser.get("/arvores/1/exportar")
    assert single.status_code == 200
    assert "arvore-0001.html" in single.headers["Content-Disposition"]
    assert b"data:image/webp;base64," in single.data
    assert b"<style>" in single.data and b"<script>" in single.data
    assert b"/static/" not in single.data
    assert b"data:image/png;base64," not in single.data
    assert b"Jackson Santos do Nascimento Junior" in single.data
    assert b"DEBORAH EVELLEN ALMEIDA REIS" in single.data

    catalog = browser.get("/exportar-catalogo")
    assert catalog.status_code == 200
    assert "index.html" in catalog.headers["Content-Disposition"]
    assert b"arvore-0001.html" in catalog.data
    assert b"data:image/png;base64," not in catalog.data
    assert b"Ver" in catalog.data
    assert b"Jackson Santos do Nascimento Junior" in catalog.data
    assert b"/static/" not in catalog.data

    all_html = browser.get("/baixar-todos-html")
    assert all_html.status_code == 200
    with zipfile.ZipFile(io.BytesIO(all_html.data)) as output:
        assert sorted(output.namelist()) == ["arvore-0001.html", "index.html"]
        assert b"arvore-0001.html" in output.read("index.html")
        assert b"data:image/webp;base64," in output.read("arvore-0001.html")
        assert b"Equipe t" in output.read("arvore-0001.html")
    assert browser.get("/exportar-todas").status_code == 200


def test_edit_e_csrf(client):
    browser, _ = client
    assert browser.post("/arvores/nova", data={"nome_comum": "Teste"}).status_code == 400
    assert browser.post("/arvores/nova", data=fields()).status_code == 302
    edited = fields()
    edited["nome_comum"] = "Ipê-roxo"
    assert browser.post("/arvores/1/editar", data=edited).status_code == 302
    assert b"Ip\xc3\xaa-roxo" in browser.get("/exportar-catalogo").data
    assert browser.post("/arvores/1/excluir", data={"csrf_token": "token-teste"}).status_code == 302
    assert browser.get("/arvores/1/exportar").status_code == 404
