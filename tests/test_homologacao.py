from io import BytesIO

import pytest
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client
from django.urls import reverse
from PIL import Image

from comum.imagens import webp
from inventario.models import Arvore
from tests.factories import ArvoreFactory


def test_senhas_argon2id_com_sais_independentes():
    senha = "Amostra da homologação 2030!"
    primeira, segunda = make_password(senha), make_password(senha)
    assert primeira.startswith("argon2$argon2id$") and segunda.startswith(
        "argon2$argon2id$"
    )
    assert primeira.split("$")[-2] != segunda.split("$")[-2]
    assert check_password(senha, primeira) and check_password(senha, segunda)


def test_foto_no_limite_em_webp_e_recusa_acima():
    entrada = BytesIO()
    Image.new("RGB", (3600, 2400), "green").save(entrada, "JPEG")
    limite = 5 * 1024 * 1024
    dados = entrada.getvalue().ljust(limite, b"\0")
    saida = webp(SimpleUploadedFile("campo.jpg", dados))
    with Image.open(BytesIO(saida)) as foto:
        assert foto.format == "WEBP" and foto.size == (1800, 1200)
    with pytest.raises(ValidationError, match="5 MB"):
        webp(SimpleUploadedFile("campo.jpg", dados + b"x"))


@pytest.mark.django_db
def test_privacidade_dados_em_repouso_e_consultas_publicas(cidadao, client):
    pessoais = (cidadao.email, cidadao.cidadao.cpf, cidadao.cidadao.telefone)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT u.email, c.cpf, c.telefone FROM identidade_usuario u "
            "JOIN identidade_cidadao c ON c.id=u.cidadao_id WHERE u.id=%s",
            [cidadao.pk],
        )
        for cifrado, claro in zip(cursor.fetchone(), pessoais, strict=True):
            assert cifrado and claro not in cifrado
    arvore = ArvoreFactory.create()
    ficha = reverse("arvore-publica", args=[arvore.uuid])
    client.force_login(cidadao)
    client.post(
        reverse("escrever-comentario", args=[arvore.uuid]), {"texto": "Copa <verde>"}
    )
    client.logout()
    for rota in (
        "/",
        ficha,
        "/transparencia/",
        "/api/mapa/",
        "/api/arvores/",
        reverse("comentarios-arvore", args=[arvore.uuid]),
    ):
        resposta = client.get(rota)
        assert resposta.status_code == 200
        assert all(dado.encode() not in resposta.content for dado in pessoais)
    assert b"Copa &lt;verde&gt;" in client.get(ficha).content


@pytest.mark.django_db
def test_formulario_exige_csrf_e_aceita_token_emitido():
    client = Client(enforce_csrf_checks=True)
    rota = reverse("cadastrar-cidadao")
    assert client.get(rota).status_code == 200
    assert client.post(rota, {}).status_code == 403
    assert (
        client.post(
            rota, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_acessos_distintos_consolidados_apos_commit(
    client, django_capture_on_commit_callbacks
):
    cache.clear()
    arvore = ArvoreFactory.create()
    rota = reverse("arvore-publica", args=[arvore.uuid])
    with django_capture_on_commit_callbacks(execute=True) as tarefas:
        for ip in ("192.0.2.1", "192.0.2.2", "192.0.2.1"):
            assert client.get(rota, REMOTE_ADDR=ip).status_code == 200
        client.head(rota, REMOTE_ADDR="192.0.2.3")
        arvore.refresh_from_db()
        assert arvore.contador_acessos == 0
    arvore.refresh_from_db()
    assert len(tarefas) == arvore.contador_acessos == 2


@pytest.mark.django_db
def test_geojson_de_dez_mil_exemplares(client):
    primeira = ArvoreFactory.create()
    extras = ArvoreFactory.build_batch(
        9999,
        bairro=primeira.bairro,
        especie=primeira.especie,
        servidor_cadastro=primeira.servidor_cadastro,
    )
    Arvore.objects.bulk_create(extras, batch_size=1000)
    dados = client.get(reverse("pontos-mapa")).json()
    assert dados["type"] == "FeatureCollection"
    pontos = {p["properties"]["codigo"]: p["geometry"] for p in dados["features"]}
    assert len(dados["features"]) == len(pontos) == 10000
    for exemplar in (primeira, extras[-1]):
        assert pontos[exemplar.codigo_identificador] == {
            "type": "Point",
            "coordinates": [float(exemplar.longitude), float(exemplar.latitude)],
        }


@pytest.mark.django_db
def test_falha_na_segunda_foto_reverte_denuncia(cidadao):
    from participacao.models import Denuncia, FotoDenuncia
    from participacao.services import abrir_denuncia
    from tests.factories import CategoriaFactory

    arvore = ArvoreFactory.create()
    entrada = BytesIO()
    Image.new("RGB", (20, 20)).save(entrada, "PNG")
    with pytest.raises(ValidationError):
        abrir_denuncia(
            autor=cidadao,
            descricao="Ramo",
            categoria=CategoriaFactory.create().uuid,
            arvore=arvore.uuid,
            fotos=(
                SimpleUploadedFile("uma.png", entrada.getvalue()),
                SimpleUploadedFile("outra.png", b"invalida"),
            ),
        )
    assert not Denuncia.objects.exists() and not FotoDenuncia.objects.exists()


@pytest.mark.django_db
def test_denuncia_vinculada_carrega_apenas_recursos_necessarios(cidadao, client):
    client.force_login(cidadao)
    arvore = ArvoreFactory.create()
    html = client.get(reverse("denunciar"), {"arvore": arvore.uuid}).content
    assert b'id="mapa"' not in html and b"portal/mapa.js" not in html
    assert b"portal/mapa.js" in client.get(reverse("denunciar")).content


@pytest.mark.django_db
def test_foto_invalida_preserva_edicao_e_foto_anterior(tecnico):
    from inventario.services import gravar_arvore
    from tests.factories import FotoArvoreFactory

    arvore = ArvoreFactory.create()
    anterior = FotoArvoreFactory.create(arvore=arvore, principal=True)
    endereco = arvore.endereco_referencia
    with pytest.raises(ValidationError):
        gravar_arvore(
            autor=tecnico,
            uuid=arvore.uuid,
            dados={"endereco_referencia": "Endereço alterado"},
            fotos=(SimpleUploadedFile("foto.jpg", b"invalida"),),
            substituir=anterior.uuid,
        )
    arvore.refresh_from_db()
    anterior.refresh_from_db()
    assert anterior.ativa and anterior.principal and arvore.fotos.count() == 1
    assert arvore.endereco_referencia == endereco


@pytest.mark.django_db
def test_senha_invalida_preserva_telefone_e_token(cidadao):
    from datetime import timedelta
    from hashlib import sha256

    from django.utils import timezone

    from identidade.models import TokenRecuperacaoSenha
    from identidade.services import atualizar_perfil, redefinir_senha

    senha = "Inicial!742-Forte"
    cidadao.set_password(senha)
    cidadao.save(update_fields=["password"])
    telefone = cidadao.cidadao.telefone
    with pytest.raises(ValidationError):
        atualizar_perfil(
            autor=cidadao, telefone="79922222222", senha_atual=senha, nova_senha="1"
        )
    token = TokenRecuperacaoSenha.objects.create(
        usuario=cidadao,
        token_hash=sha256(b"amostra").hexdigest(),
        expira_em=timezone.now() + timedelta(hours=1),
    )
    with pytest.raises(ValidationError):
        redefinir_senha("amostra", "1")
    token.refresh_from_db()
    cidadao.refresh_from_db()
    assert token.usado_em is None and cidadao.cidadao.telefone == telefone
    assert cidadao.check_password(senha)
