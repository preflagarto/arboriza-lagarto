import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from urllib.parse import urlsplit

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import (
    IntegrityError,
    close_old_connections,
    connection,
    connections,
    transaction,
)
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from catalogos.models import CondicaoFitossanitaria
from identidade.models import TokenRecuperacaoSenha, Usuario
from inventario.models import Arvore, Estado
from participacao.models import Comentario, Denuncia
from tests.factories import (
    ArvoreFactory,
    BairroFactory,
    CategoriaFactory,
    CidadaoFactory,
    DenunciaFactory,
    EspecieFactory,
)

pytestmark = pytest.mark.django_db


def imagem():
    buffer = BytesIO()
    Image.new("RGB", (40, 30), "green").save(buffer, "PNG")
    return SimpleUploadedFile("copa.png", buffer.getvalue(), "image/png")


def test_conta_e_recuperacao_de_uso_unico(client, django_capture_on_commit_callbacks):
    dados = dict(
        nome_completo="Ana",
        email="ana@example.org",
        telefone="79911112222",
        cpf="52998224725",
        senha="Inicial!742-Forte",
        aceite="on",
    )
    url = reverse("cadastrar-cidadao")
    assert client.post(url, {**dados, "cpf": "11111111111"}).status_code == 200
    assert Usuario.objects.count() == 0
    assert client.post(url, dados).url == reverse("conta-login")
    conta = Usuario.objects.get()
    assert client.post(url, dados).status_code == 200 and Usuario.objects.count() == 1
    assert client.post(
        reverse("conta-login"), {"username": dados["email"], "password": dados["senha"]}
    ).url == reverse("minha-conta")
    nova = {
        "telefone": "79922223333",
        "senha_atual": dados["senha"],
        "email": "outra@example.org",
        "cpf": "123",
    }
    assert client.post(reverse("minha-conta"), nova).status_code == 302
    conta.refresh_from_db()
    assert conta.cidadao is not None
    assert (
        conta.cidadao.telefone == nova["telefone"]
        and conta.email == dados["email"]
        and conta.cidadao.cpf == dados["cpf"]
    )
    client.logout()

    def recuperar(email):
        with django_capture_on_commit_callbacks(execute=True):
            return client.post(reverse("recuperar-senha"), {"email": email})

    assert (
        "Se houver" in recuperar("desconhecido@example.org").content.decode()
        and len(mail.outbox) == 0
    )
    recuperar(conta.email)

    def link():
        resultado = re.search(r"https?://\S+", str(mail.outbox[-1].body))
        assert resultado is not None
        return urlsplit(resultado.group()).path

    expirado = link()
    TokenRecuperacaoSenha.objects.update(
        expira_em=timezone.now() - timedelta(seconds=1)
    )
    senha = {"senha": "Nova-294!Segura"}
    assert "inválido" in client.post(expirado, senha).content.decode()
    recuperar(conta.email)
    atual = link()
    assert atual != expirado and TokenRecuperacaoSenha.objects.count() == 1
    assert client.post(atual, senha).status_code == 302
    assert "inválido" in client.post(atual, senha).content.decode()
    conta.refresh_from_db()
    assert conta.check_password(senha["senha"])


def test_inventario_foto_qr_mapa_e_supressao(
    tecnico, cidadao, client, django_capture_on_commit_callbacks
):
    especie, bairro = EspecieFactory.create(), BairroFactory.create()
    dados = {
        "especie": especie.uuid,
        "bairro": bairro.uuid,
        "porte_estimado": "MEDIO",
        "estado_fitossanitario": "SAUDAVEL",
        "endereco_referencia": "Praça do Mercado",
        "latitude": "-10.123456",
        "longitude": "-37.234567",
    }
    api = APIClient()
    lista = reverse("arvore-lista")
    for usuario in (None, cidadao):
        api.force_authenticate(user=usuario)
        assert api.post(lista, dados).status_code == 403
    api.force_authenticate(user=tecnico)
    assert api.post(lista, dados).status_code == 400
    assert (
        api.post(
            lista, {**dados, "fotos": SimpleUploadedFile("falha.png", b"x")}
        ).status_code
        == 400
    )
    assert not Arvore.objects.exists()
    resposta = api.post(lista, {**dados, "fotos": imagem()})
    assert resposta.status_code == 201, resposta.content
    item = resposta.json()
    uuid = item["uuid"]
    detalhe = reverse("arvore-detalhe", args=[uuid])
    ficha = reverse("arvore-publica", args=[uuid])
    assert api.post(lista, {**dados, "fotos": imagem()}).status_code == 400
    assert (
        api.patch(
            detalhe,
            {
                "endereco_referencia": "Praça nova",
                "substituir_foto": item["fotos"][0]["uuid"],
                "fotos": imagem(),
            },
        ).status_code
        == 200
    )
    assert client.get(item["fotos"][0]["url_arquivo"]).status_code == 404
    ponto = client.get(reverse("pontos-mapa"), {"busca": "Praça nova"}).json()[
        "features"
    ][0]
    assert ponto["geometry"]["coordinates"] == [-37.234567, -10.123456]
    assert (
        ponto["properties"]["url"] == ficha
        and client.get(ponto["properties"]["foto"])["Content-Type"] == "image/webp"
    )
    assert (
        ficha in client.get("/").content.decode()
        and client.get("/mapa/").status_code == 200
    )
    assert api.patch(detalhe, {"estado_fitossanitario": "SUPRIMIDA"}).status_code == 400
    qr = client.get(item["qr_code_png_url"]).content
    assert min(Image.open(BytesIO(qr)).size) >= 1000
    if leitor := shutil.which("zbarimg"):
        url = (
            subprocess.run(
                [leitor, "--quiet", "--raw", "--nodbus", "-"],
                input=qr,
                capture_output=True,
                check=True,
            )
            .stdout.decode()
            .strip()
        )
        assert url == "http://127.0.0.1:8000" + ficha
    assert b"<svg" in client.get(item["qr_code_svg_url"]).content
    evento = api.post(
        reverse("registrar-intervencao", args=[uuid]),
        {
            "tipo_acao": "SUPRESSAO",
            "data_intervencao": "2026-01-01",
            "estado_resultante": "SUPRIMIDA",
            "parecer_tecnico": "Queda na praça",
            "fotos": imagem(),
        },
    )
    assert evento.status_code == 201
    assert client.get(item["qr_code_png_url"]).content == qr
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(2):
            assert "Queda na praça" in client.get(ficha).content.decode()
    arvore = Arvore.objects.get()
    assert arvore.contador_acessos == 1
    assert (
        client.get(arvore.intervencoes.get().fotos.get().url_arquivo)["Content-Type"]
        == "image/webp"
    )
    with (
        pytest.raises(IntegrityError, match="supressão"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute("DELETE FROM inventario_arvore WHERE id = %s", [arvore.pk])
    client.force_login(tecnico)
    for rota in ("nova-arvore", "painel-equipe", "fila-equipe"):
        assert client.get(reverse(rota)).status_code == 200
    assert client.get(reverse("editar-arvore", args=[uuid])).status_code == 200


def test_autoria_e_moderacao(admin, tecnico, cidadao, client):
    arvore = ArvoreFactory.create()
    outro = Usuario.objects.create_user(
        email="outro@example.org",
        nome_completo="Outro",
        cidadao=CidadaoFactory.build(cpf="11144477735"),
    )
    api = APIClient()
    url = reverse("comentarios-arvore", args=[arvore.uuid])
    assert (
        api.get(url).json() == []
        and api.post(url, {"texto": "teste"}).status_code == 403
    )
    api.force_authenticate(user=cidadao)
    item = api.post(url, {"texto": "Árvore da praça"}).json()["uuid"]
    comentario = reverse("meu-comentario", args=[item])
    assert api.patch(comentario, {"texto": "Folhas verdes"}).status_code == 204
    api.force_authenticate(user=outro)
    assert (
        api.delete(comentario).status_code == 404
        and api.patch(comentario, {"texto": "x"}).status_code == 404
    )
    publico = client.get(url).json()[0]
    assert (
        publico["autor"] == cidadao.nome_completo
        and publico["texto"] == "Folhas verdes"
        and "email" not in publico
    )
    moderar = reverse("moderar", args=[item])
    api.force_authenticate(user=tecnico)
    assert api.post(moderar, {"motivo": "Spam"}).status_code == 403
    api.force_authenticate(user=admin)
    assert api.post(moderar, {"motivo": " "}).status_code == 400
    assert api.post(moderar, {"motivo": "Spam"}).status_code == 204
    assert (
        client.get(url).json() == []
        and Comentario.objects.get(uuid=item).motivo_moderacao == "Spam"
    )
    assert (
        "Folhas verdes"
        not in client.get(
            reverse("arvore-publica", args=[arvore.uuid])
        ).content.decode()
    )
    api.force_authenticate(user=cidadao)
    outro_item = api.post(url, {"texto": "Observação"}).json()["uuid"]
    assert (
        api.delete(reverse("meu-comentario", args=[outro_item])).status_code == 204
        and client.get(url).json() == []
    )


@pytest.mark.parametrize("destino", ["CONCLUIDA", "IMPROCEDENTE"])
def test_denuncia_por_ponto_e_arvore_e_notificacao(
    destino, tecnico, cidadao, client, django_capture_on_commit_callbacks
):
    arvore = ArvoreFactory.create()
    categoria = CategoriaFactory.create()
    api = APIClient()
    api.force_authenticate(user=cidadao)
    base = {"categoria": categoria.uuid, "descricao": "Galho quebrado"}
    fila = reverse("fila-denuncias")
    assert api.post(fila, base).status_code == 400
    ponto = {
        **base,
        "latitude": "-10.917000",
        "longitude": "-37.660000",
        "bairro": arvore.bairro.uuid,
    }
    assert api.post(fila, {**ponto, "arvore": arvore.uuid}).status_code == 400
    resposta = api.post(fila, {**ponto, "fotos": imagem()})
    assert resposta.status_code == 201, resposta.content
    uuid = resposta.json()["uuid"]
    arv = api.post(fila, {**base, "arvore": arvore.uuid})
    assert (
        arv.status_code == 201
        and resposta.json()["protocolo"] != arv.json()["protocolo"]
    )
    denuncia = Denuncia.objects.get(uuid=uuid)
    url = reverse("anexo-denuncia", args=[uuid, denuncia.fotos.get().uuid])
    assert api.get(url).status_code == 200 and client.get(url).status_code == 403
    estranho = Usuario.objects.create_user(
        email="outro@example.org",
        nome_completo="Outro",
        cidadao=CidadaoFactory.build(cpf="11144477735"),
    )
    api.force_authenticate(user=estranho)
    assert (
        api.get(reverse("detalhe-denuncia", args=[uuid])).status_code == 404
        and api.get(url).status_code == 404
    )
    api.force_authenticate(user=tecnico)
    for status in ["EM_ANALISE", "VISTORIA_AGENDADA", destino]:
        with django_capture_on_commit_callbacks(execute=True):
            resposta = api.post(
                reverse("tramitar-denuncia", args=[uuid]),
                {
                    "status_novo": status,
                    "parecer_tecnico": "Parecer de campo",
                    "observacoes_vistoria": "Equipe no local",
                    "fotos": imagem(),
                },
            )
            assert resposta.status_code == 201, resposta.content
    assert len(mail.outbox) == 3 and denuncia.fotos.count() == 4
    client.force_login(cidadao)
    assert "Parecer de campo" in client.get(reverse("minha-conta")).content.decode()
    assert destino == api.get(reverse("detalhe-denuncia", args=[uuid])).json()["status"]
    assert client.get(reverse("consulta-denuncia", args=[uuid])).status_code == 200


def test_relatorios_parametros_auditoria_e_transparencia(
    admin, tecnico, cidadao, client
):
    api = APIClient()
    url = reverse("parametros-bairros")
    audit = reverse("auditoria")
    for usuario in (None, cidadao, tecnico):
        api.force_authenticate(user=usuario)
        assert (
            api.get(audit).status_code == 403
            and api.post(url, {"nome": "Centro"}).status_code == 403
        )
    api.force_authenticate(user=admin)
    criado = api.post(url, {"nome": "Centro"})
    assert criado.status_code == 201, criado.content
    bairro = criado.json()["uuid"]
    assert (
        api.patch(
            reverse("editar-bairros", args=[bairro]), {"nome": "Centro Novo"}
        ).status_code
        == 200
    )
    assert (
        api.get(
            audit,
            {
                "usuario": admin.uuid,
                "acao": "GESTAO_PARAMETRO",
                "inicio": timezone.localdate(),
                "fim": timezone.localdate(),
            },
        ).json()["count"]
        == 2
    )
    assert (
        api.get(audit, {"inicio": "2026-10-10", "fim": "2026-10-09"}).status_code == 400
    )
    assert api.get(audit, {"usuario": tecnico.uuid}).json()["count"] == 0
    a, b = ArvoreFactory.create(contador_acessos=9), ArvoreFactory.create()
    DenunciaFactory.create(status="CONCLUIDA", cidadao=cidadao.cidadao)
    d = DenunciaFactory.create(status="ABERTA", cidadao=cidadao.cidadao)
    api.force_authenticate(user=tecnico)
    assert (
        api.get(reverse("indicadores")).json()["arvores"]["mais_acessadas"][0][
            "codigo_identificador"
        ]
        == a.codigo_identificador
    )
    assert api.get(reverse("exportar-arvores"), {"formato": "xml"}).status_code == 400
    for rota, filtro, esperado, ausente in [
        (
            "exportar-arvores",
            {"bairro": a.bairro.uuid},
            a.codigo_identificador,
            b.codigo_identificador,
        ),
        ("exportar-denuncias", {"status": "ABERTA"}, d.protocolo, "CONCLUIDA"),
    ]:
        csv = api.get(reverse(rota), filtro).content.decode()
        pdf = api.get(reverse(rota), {**filtro, "formato": "pdf"})
        assert (
            esperado in csv and ausente not in csv and pdf.content.startswith(b"%PDF")
        )
        if leitor := shutil.which("pdftotext"):
            texto = subprocess.run(
                [leitor, "-", "-"], input=pdf.content, check=True, capture_output=True
            ).stdout.decode()
            assert esperado in texto and ausente not in texto
    publica = client.get(reverse("transparencia")).content.decode()
    assert (
        "50,0%" in publica
        and a.bairro.nome in publica
        and a.especie.nome_cientifico in publica
    )
    for dado in (
        cidadao.email,
        cidadao.cidadao.cpf,
        cidadao.cidadao.telefone,
        d.protocolo,
    ):
        assert dado not in publica
    api.force_authenticate(user=admin)
    assert (
        api.patch(
            reverse("editar-servidor", args=[tecnico.uuid]), {"is_active": False}
        ).status_code
        == 200
    )
    tecnico.refresh_from_db()
    api.force_authenticate(user=tecnico)
    assert api.get(reverse("indicadores")).status_code == 403
    assert api.get(reverse("exportar-denuncias"), {"formato": "pdf"}).status_code == 403


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("recurso", ["coordenadas", "reativacao"])
def test_unicidade_sob_concorrencia(recurso):
    if recurso == "reativacao":
        contas = []
        for nome in ("A", "B"):
            usuario = Usuario.objects.create_user(
                email="repetido@example.org",
                nome_completo=nome,
                cidadao=CidadaoFactory.build(),
            )
            Usuario.objects.filter(pk=usuario.pk).update(is_active=False)
            contas.append(usuario.pk)
    else:
        # O flush entre testes transacionais também limpa os dados da migração.
        CondicaoFitossanitaria.objects.get_or_create(
            codigo=Estado.SAUDAVEL, defaults={"nome": Estado.SAUDAVEL.label}
        )
        primeira, segunda = ArvoreFactory.create(), ArvoreFactory.create()
        contas = [primeira.pk, segunda.pk]
    barreira = Barrier(2)

    def executar(pk):
        close_old_connections()
        try:
            with transaction.atomic():
                barreira.wait(timeout=10)
                if recurso == "reativacao":
                    Usuario.objects.filter(pk=pk).update(is_active=True)
                else:
                    Arvore.objects.filter(pk=pk).update(
                        latitude="-10.901000", longitude="-37.601000"
                    )
            return True
        except IntegrityError:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(executar, contas)) == [False, True]


def test_fluxos_de_campo_pelos_formularios(tecnico, cidadao, client):
    especie, bairro = EspecieFactory.create(), BairroFactory.create()
    categoria = CategoriaFactory.create()
    client.force_login(tecnico)
    dados = {
        "especie": especie.pk,
        "bairro": bairro.pk,
        "latitude": "-10.910123",
        "longitude": "-37.662345",
        "endereco_referencia": "Praça",
        "porte_estimado": "MEDIO",
        "estado_fitossanitario": "SAUDAVEL",
        "observacoes": "Plantada na entrada da praça.",
    }
    nova = client.post(reverse("nova-arvore"), {**dados, "fotos": imagem()})
    assert nova.status_code == 302, nova.content
    arvore = Arvore.objects.get()
    ficha = reverse("arvore-publica", args=[arvore.uuid])
    assert nova.url == ficha
    assert dados["observacoes"] in client.get(ficha).content.decode()
    editar = reverse("editar-arvore", args=[arvore.uuid])
    assert (
        client.get(editar).context["form"]["observacoes"].value()
        == dados["observacoes"]
    )
    alteracao = {**dados, "observacoes": "Vistoria em campo.\nCopa < 3 m."}
    assert client.post(editar, alteracao).url == ficha
    for url in (reverse("catalogo-publico"), ficha):
        html = client.get(url).content.decode()
        assert "Copa &lt; 3 m." in html
        assert dados["observacoes"] not in html
    resposta = client.post(
        reverse("nova-intervencao", args=[arvore.uuid]),
        {
            "data_intervencao": "2026-02-01",
            "tipo_acao": "PODA",
            "estado_resultante": "SAUDAVEL",
            "parecer_tecnico": "Remoção de galho seco",
            "fotos": imagem(),
        },
    )
    assert resposta.status_code == 302, resposta.content
    client.force_login(cidadao)
    assert (
        client.post(
            reverse("escrever-comentario", args=[arvore.uuid]), {"texto": "<b>Copa</b>"}
        ).url
        == ficha
    )
    assert "&lt;b&gt;Copa&lt;/b&gt;" in client.get(ficha).content.decode()
    resposta = client.post(
        reverse("denunciar") + "?arvore=" + str(arvore.uuid),
        {
            "categoria": categoria.uuid,
            "descricao": "Galho próximo à via",
            "fotos": imagem(),
        },
    )
    assert resposta.status_code == 302, resposta.content
    denuncia = Denuncia.objects.get()
    assert denuncia.arvore == arvore
    client.force_login(tecnico)
    url = reverse("consulta-denuncia", args=[denuncia.uuid])
    assert (
        client.post(
            url, {"status_novo": "EM_ANALISE", "parecer_tecnico": "Recebido"}
        ).url
        == url
    )
    client.force_login(cidadao)
    assert (
        "Recebido" in client.get(url).content.decode()
        and client.post(url, {}).status_code == 403
    )


def test_listagem_de_gestao_filtra_e_autoriza(client, tecnico, cidadao):
    arvore = ArvoreFactory.create()
    outra = ArvoreFactory.create()
    url = reverse("listar-arvores")
    assert client.get(url).status_code == 302
    client.force_login(cidadao)
    assert client.get(url).status_code == 403
    client.force_login(tecnico)
    resposta = client.get(
        url, {"busca": arvore.codigo_identificador, "bairro": arvore.bairro.uuid}
    )
    assert list(resposta.context["pagina"]) == [arvore]
    html = resposta.content.decode()
    assert reverse("nova-intervencao", args=[arvore.uuid]) in html
    assert reverse("editar-arvore", args=[outra.uuid]) not in html


def test_painel_exibe_pendencias_da_equipe(client, tecnico):
    aberta = DenunciaFactory.create(status="ABERTA")
    encerrada = DenunciaFactory.create(status="CONCLUIDA")
    client.force_login(tecnico)
    resposta = client.get(reverse("painel-equipe"))
    assert resposta.context["total_pendencias"] == 1
    html = resposta.content.decode()
    assert reverse("consulta-denuncia", args=[aberta.uuid]) in html
    assert encerrada.protocolo not in html
    assert reverse("listar-arvores") in html
