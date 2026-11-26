import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.urls import reverse

from identidade.models import Cidadao, Perfil, Servidor
from inventario.models import Arvore
from tests.factories import ArvoreFactory, CidadaoFactory, ServidorFactory

pytestmark = pytest.mark.django_db


def test_login_por_email_e_dados_protegidos():
    cidadao = CidadaoFactory.build()
    usuario = get_user_model().objects.create_user(
        email="Maria@Example.org",
        password="teste-local",
        nome_completo="Maria",
        cidadao=cidadao,
    )
    assert authenticate(email=" MARIA@example.org ", password="teste-local") == usuario
    assert authenticate(email=usuario.email, password="incorreta") is None
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT email, cpf, telefone FROM identidade_usuario u JOIN identidade_cidadao c ON u.cidadao_id = c.id WHERE u.id = %s",
            [usuario.pk],
        )
        email, cpf, telefone = cursor.fetchone()
    assert (
        usuario.email not in email
        and cidadao.cpf not in cpf
        and cidadao.telefone not in telefone
    )
    assert Cidadao.objects.get(pk=cidadao.pk).cpf == cidadao.cpf
    usuario.is_active = False
    usuario.save(update_fields=["is_active"])
    assert authenticate(email=usuario.email, password="teste-local") is None


def test_cpf_ativo_unico_e_rollback():
    contas = get_user_model().objects
    conta = contas.create_user(
        email="um@example.org", nome_completo="Um", cidadao=CidadaoFactory.build()
    )
    with pytest.raises(ValidationError):
        contas.create_user(
            email="dois@example.org",
            nome_completo="Dois",
            cidadao=CidadaoFactory.build(),
        )
    assert Cidadao.objects.count() == 1
    conta.is_active = False
    conta.save(update_fields=["is_active"])
    contas.create_user(
        email="UM@example.org", nome_completo="Um", cidadao=CidadaoFactory.build()
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        contas.filter(pk=conta.pk).update(is_active=True)


def test_perfil_valido_exigido_no_servico_e_no_banco():
    contas = get_user_model().objects
    with pytest.raises(ValidationError):
        contas.create_user(
            email="invalido@example.org",
            nome_completo="Inválido",
            servidor=ServidorFactory.build(),
        )
    assert not Servidor.objects.exists()
    usuario = contas.create_superuser(
        email="admin@example.org",
        nome_completo="Admin",
        servidor=ServidorFactory.build(),
    )
    assert usuario.perfil == Perfil.ADMINISTRADOR and usuario.servidor_id
    with pytest.raises(IntegrityError), transaction.atomic():
        contas.filter(pk=usuario.pk).update(perfil=Perfil.PUBLICO)


def test_catalogo_e_api_publica_por_uuid(client):
    assert "Nenhuma árvore cadastrada" in client.get("/").content.decode()
    arvore = ArvoreFactory.create()
    assert arvore.codigo_identificador in client.get("/").content.decode()
    detalhe = reverse("arvore-detalhe", kwargs={"uuid": arvore.uuid})
    dados = client.get(detalhe).json()
    assert dados["uuid"] == str(arvore.uuid)
    assert dados["codigo_identificador"] == arvore.codigo_identificador
    assert "id" not in dados and "servidor_cadastro" not in dados
    assert client.get("/api/arvores/").json()["results"] == [dados]
    assert client.get(f"/api/arvores/{arvore.pk}/").status_code == 404
    assert client.post(detalhe).status_code == 405


def test_unicidade_de_coordenadas():
    arvore = ArvoreFactory.create()
    with pytest.raises(IntegrityError), transaction.atomic():
        ArvoreFactory(latitude=arvore.latitude, longitude=arvore.longitude)
    assert Arvore.objects.count() == 1
