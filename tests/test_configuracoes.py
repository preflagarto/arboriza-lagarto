import pytest
from django.contrib.auth import SESSION_KEY
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APIClient

from auditoria.models import AcaoAuditoria, LogAuditoria
from catalogos.models import CondicaoFitossanitaria
from catalogos.services import adicionar_condicao
from identidade.models import Perfil, TokenRecuperacaoSenha, Usuario
from identidade.services import remover_usuario
from inventario.models import Acao, Arvore, Estado
from participacao.models import Comentario
from participacao.selectors import configuracao_comentarios
from participacao.services import configurar_comentarios, moderar_comentario
from tests.factories import ArvoreFactory

pytestmark = pytest.mark.django_db


def test_configuracoes_restritas_a_administradores(client, admin, tecnico, cidadao):
    rotas = [
        reverse(f"configuracoes-{nome}")
        for nome in (
            "usuarios",
            "novo-usuario",
            "condicoes",
            "comentarios",
            "auditoria",
        )
    ]
    for pessoa, codigo in ((None, 302), (cidadao, 403), (tecnico, 403), (admin, 200)):
        if pessoa:
            client.force_login(pessoa)
        for rota in rotas:
            assert client.get(rota).status_code == codigo, rota
            if codigo != 200:
                assert client.post(rota, {}).status_code == codigo, rota
    assert b"<summary>Configura" in client.get(reverse("painel-equipe")).content


def test_gestao_de_usuarios_e_historico_filtrado(client, admin, tecnico):
    client.force_login(admin)
    dados = {
        "nome_completo": "Nova Técnica",
        "email": "nova-tecnica@example.org",
        "cargo": "Analista ambiental",
        "matricula": "CFG-22",
        "perfil": Perfil.TECNICO,
        "password": "Senha-forte-para-expediente-77",
    }
    assert client.post(reverse("configuracoes-novo-usuario"), dados).status_code == 302
    funcao = Usuario.objects.get(servidor__matricula=dados["matricula"])
    assert funcao.check_password(dados.pop("password"))
    rota = reverse("configuracoes-editar-usuario", args=[funcao.uuid])
    dados.update(cargo="Fiscal ambiental", perfil=Perfil.ADMINISTRADOR)
    assert client.post(rota, dados).status_code == 302
    funcao.refresh_from_db()
    assert not funcao.is_active and funcao.perfil == Perfil.ADMINISTRADOR
    assert client.post(rota, {**dados, "is_active": "on"}).status_code == 302
    funcao.refresh_from_db()
    assert funcao.is_active

    self_edit = client.post(
        reverse("configuracoes-editar-usuario", args=[admin.uuid]),
        {
            "nome_completo": admin.nome_completo,
            "email": admin.email,
            "cargo": "Administrador",
            "matricula": admin.servidor.matricula,
            "perfil": Perfil.TECNICO,
        },
    )
    assert self_edit.context["form"].non_field_errors()
    admin.refresh_from_db()
    assert admin.is_active and admin.is_superuser

    historico = reverse("configuracoes-auditoria")
    resposta = client.get(
        historico, {"usuario": str(admin.uuid), "acao": AcaoAuditoria.GESTAO_USUARIO}
    )
    assert resposta.status_code == 200
    assert (
        b"Analista ambiental" in resposta.content
        and b"Fiscal ambiental" in resposta.content
    )
    assert b"nova-tecnica@example.org" not in resposta.content
    assert all(
        registro.servidor_id == admin.servidor_id
        for registro in resposta.context["pagina"]
    )
    assert (
        client.get(historico, {"usuario": str(tecnico.uuid)})
        .context["pagina"]
        .paginator.count
        == 0
    )
    assert (
        client.get(historico, {"inicio": "2026-12-18", "fim": "2026-01-01"}).status_code
        == 400
    )


def test_controle_geral_de_cidadaos(client, admin, cidadao):
    senha = "Senha-teste-controle-global-123"
    for conta in (admin, cidadao):
        conta.set_password(senha)
        conta.save(update_fields=["password"])

    login = reverse("conta-login")
    cadastro = reverse("cadastrar-cidadao")
    usuarios = reverse("configuracoes-usuarios")
    cidadao_client = client.__class__()
    assert cadastro in cidadao_client.get(login).content.decode()
    assert cidadao_client.login(username=cidadao.email, password=senha)

    client.force_login(admin)
    assert client.post(usuarios, {}).status_code == 302
    assert cadastro not in client.get(login).content.decode()
    assert client.get(cadastro).status_code == 403
    assert client.post(cadastro, {}).status_code == 403
    assert cidadao_client.get(reverse("minha-conta")).status_code == 302
    cidadao_client.logout()
    resposta = cidadao_client.post(
        login, {"username": cidadao.email, "password": senha}
    )
    assert resposta.context["form"].non_field_errors()
    assert SESSION_KEY not in cidadao_client.session
    client.logout()
    assert client.login(username=admin.email, password=senha)

    assert client.post(usuarios, {"acesso_ativo": "on"}).status_code == 302
    assert cadastro in cidadao_client.get(login).content.decode()
    assert cidadao_client.login(username=cidadao.email, password=senha)


def test_administrador_gerencia_situacao_de_cidadao(client, admin, cidadao):
    client.force_login(admin)
    resposta = client.get(reverse("configuracoes-usuarios"), {"perfil": Perfil.PUBLICO})
    assert list(resposta.context["pagina"]) == [cidadao]
    rota = reverse("configuracoes-editar-usuario", args=[cidadao.uuid])
    assert client.get(rota).status_code == 200
    assert client.post(rota, {"perfil": Perfil.ADMINISTRADOR}).status_code == 302
    cidadao.refresh_from_db()
    assert cidadao.perfil == Perfil.PUBLICO and not cidadao.is_active
    assert client.post(rota, {"is_active": "on"}).status_code == 302
    cidadao.refresh_from_db()
    assert cidadao.is_active


@pytest.mark.parametrize("perfil", [Perfil.PUBLICO, Perfil.TECNICO])
def test_administrador_remove_conta_apos_confirmar(
    client, admin, tecnico, cidadao, perfil
):
    conta = cidadao if perfil == Perfil.PUBLICO else tecnico
    vinculo = conta.cidadao if perfil == Perfil.PUBLICO else conta.servidor
    assert vinculo is not None
    rota = reverse("configuracoes-remover-usuario", args=[conta.uuid])
    edicao = reverse("configuracoes-editar-usuario", args=[conta.uuid])

    client.force_login(tecnico)
    assert client.post(rota).status_code == 403
    client.force_login(admin)
    assert rota in client.get(edicao).content.decode()
    assert "Confirmar remoção" in client.get(rota).content.decode()
    assert Usuario.objects.filter(pk=conta.pk).exists()
    token = TokenRecuperacaoSenha.objects.create(
        usuario=conta, token_hash="teste-remocao", expira_em=conta.criado_em
    )

    resposta = client.post(rota)
    assert resposta.status_code == 302
    assert resposta.url == reverse("configuracoes-usuarios")
    assert client.get(edicao).status_code == 404
    assert not type(vinculo).objects.filter(pk=vinculo.pk).exists()
    assert not TokenRecuperacaoSenha.objects.filter(pk=token.pk).exists()
    assert LogAuditoria.objects.filter(
        servidor=admin.servidor,
        tipo_acao=AcaoAuditoria.GESTAO_USUARIO,
        id_registro_afetado=str(conta.uuid),
        dados_novos={"removido": True},
    ).exists()


def test_remocao_preserva_conta_propria_e_conta_com_historico(client, admin, cidadao):
    comentario = Comentario.objects.create(
        arvore=ArvoreFactory.create(), cidadao=cidadao.cidadao, texto="Observação"
    )
    client.force_login(admin)
    propria = reverse("configuracoes-remover-usuario", args=[admin.uuid])
    assert client.post(propria).status_code == 403
    rota = reverse("configuracoes-remover-usuario", args=[cidadao.uuid])
    resposta = client.post(rota)
    assert resposta.status_code == 409
    assert "Desative a conta" in resposta.content.decode()
    assert Usuario.objects.filter(pk=cidadao.pk, is_active=True).exists()
    assert Comentario.objects.filter(pk=comentario.pk).exists()


def test_condicao_disponivel_no_inventario_e_nos_indicadores(client, admin, tecnico):
    client.force_login(admin)
    rota = reverse("configuracoes-condicoes")
    assert (
        client.post(rota, {"codigo": "INFESTADA", "nome": "Infestada"}).status_code
        == 302
    )
    duplicada = client.post(rota, {"codigo": "OUTRA", "nome": "infestada"})
    assert duplicada.context["form"].errors
    condicao = CondicaoFitossanitaria.objects.get(codigo="INFESTADA")
    assert LogAuditoria.objects.get(
        id_registro_afetado=str(condicao.uuid)
    ).dados_novos == {
        "codigo": "INFESTADA",
        "nome": "Infestada",
    }

    arvore = ArvoreFactory.create()
    client.force_login(tecnico)
    assert b"Infestada" in client.get(reverse("nova-arvore")).content
    assert (
        b"Infestada"
        in client.get(reverse("nova-intervencao", args=[arvore.uuid])).content
    )

    api = APIClient()
    api.force_authenticate(tecnico)
    url = reverse("registrar-intervencao", args=[arvore.uuid])
    dados = {
        "tipo_acao": Acao.TRATAMENTO_FITOSSANITARIO,
        "data_intervencao": "2026-01-01",
        "parecer_tecnico": "Inspeção",
        "estado_resultante": "INFESTADA",
    }
    assert api.post(url, {**dados, "estado_resultante": "INVALIDA"}).status_code == 400
    assert api.post(url, dados).json()["estado_resultante"] == "INFESTADA"
    assert (
        api.get(reverse("arvore-lista"), {"estado": "INFESTADA"}).json()["count"] == 1
    )
    pontos = client.get(reverse("pontos-mapa"), {"estado": "INFESTADA"}).json()
    assert pontos["features"][0]["properties"]["rotulo"] == "Infestada"
    assert (
        b"Infestada"
        in client.get(reverse("arvore-publica", args=[arvore.uuid])).content
    )
    assert b"Infestada" in client.get(reverse("transparencia")).content
    assert (
        b"Infestada"
        in client.get(reverse("catalogo-publico"), {"estado": "INFESTADA"}).content
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Arvore.objects.filter(pk=arvore.pk).update(estado_fitossanitario="INVALIDA")
    assert CondicaoFitossanitaria.objects.filter(codigo__in=Estado.values).count() == 4


def test_politica_de_comentarios_portal_e_api(client, admin, cidadao):
    arvore = ArvoreFactory.create()
    ficha = reverse("arvore-publica", args=[arvore.uuid])
    postar = reverse("escrever-comentario", args=[arvore.uuid])
    api_url = reverse("comentarios-arvore", args=[arvore.uuid])
    config = reverse("configuracoes-comentarios")
    client.force_login(admin)
    assert (
        client.post(
            config, {"publicacao_ativa": "on", "moderacao_previa": "on"}
        ).status_code
        == 302
    )

    client.force_login(cidadao)
    assert client.post(postar, {"texto": "Observação para revisão"}).status_code == 302
    item = Comentario.objects.get(arvore=arvore)
    assert item.pendente_moderacao
    assert "Aguardando moderação." in client.get(ficha).content.decode()
    assert client.get(api_url).json() == []
    client.logout()
    assert item.texto not in client.get(ficha).content.decode()

    client.force_login(admin)
    moderar = reverse("configuracoes-moderar", args=[item.uuid])
    assert client.get(moderar).status_code == 200
    assert (
        client.post(
            moderar, {"acao": "aprovar", "versao": item.atualizado_em.isoformat()}
        ).status_code
        == 302
    )
    assert client.get(api_url).json()[0]["texto"] == item.texto
    item.refresh_from_db()
    versao_aprovada = item.atualizado_em.isoformat()

    api = APIClient()
    api.force_authenticate(cidadao)
    assert (
        api.patch(
            reverse("meu-comentario", args=[item.uuid]), {"texto": "Texto atualizado"}
        ).status_code
        == 204
    )
    assert client.get(api_url).json() == []
    resposta = client.post(moderar, {"acao": "aprovar", "versao": versao_aprovada})
    assert "O comentário mudou" in resposta.content.decode()
    item.refresh_from_db()
    resposta = client.post(
        moderar, {"acao": "ocultar", "versao": item.atualizado_em.isoformat()}
    )
    assert resposta.context["form"].errors["motivo"]
    assert (
        client.post(
            moderar,
            {
                "acao": "ocultar",
                "motivo": "Motivo registrado",
                "versao": item.atualizado_em.isoformat(),
            },
        ).status_code
        == 302
    )
    assert (
        LogAuditoria.objects.filter(
            tipo_acao=AcaoAuditoria.MODERACAO_COMENTARIO,
            id_registro_afetado=str(item.uuid),
        ).count()
        == 2
    )

    assert client.post(config, {}).status_code == 302
    client.force_login(cidadao)
    assert client.post(postar, {"texto": "Bloqueado"}).status_code == 400
    assert api.post(api_url, {"texto": "Bloqueado"}).status_code == 400
    assert (
        "envio de novos comentários está desativado"
        in client.get(ficha).content.decode()
    )


def test_configuracoes_revertem_se_auditoria_falha(admin, cidadao, mocker):
    mocker.patch("identidade.services.registrar_acao", side_effect=RuntimeError)
    with pytest.raises(RuntimeError):
        remover_usuario(autor=admin, uuid=cidadao.uuid)
    cidadao.refresh_from_db()

    mocker.patch("catalogos.services.registrar_acao", side_effect=RuntimeError)
    with pytest.raises(ValidationError):
        adicionar_condicao(autor=admin, codigo="inválido", nome="Outra condição")
    with pytest.raises(RuntimeError):
        adicionar_condicao(autor=admin, codigo="SECA", nome="Seca")
    assert not CondicaoFitossanitaria.objects.filter(codigo="SECA").exists()

    arvore = ArvoreFactory.create()
    item = Comentario.objects.create(
        arvore=arvore,
        cidadao=cidadao.cidadao,
        texto="A revisar",
        pendente_moderacao=True,
    )
    mocker.patch("participacao.services.registrar_acao", side_effect=RuntimeError)
    with pytest.raises(RuntimeError):
        configurar_comentarios(
            autor=admin, publicacao_ativa=False, moderacao_previa=True
        )
    assert configuracao_comentarios().publicacao_ativa
    with pytest.raises(RuntimeError):
        moderar_comentario(autor=admin, uuid=item.uuid, motivo=None)
    item.refresh_from_db()
    assert item.pendente_moderacao and not item.oculto and item.moderado_em is None
