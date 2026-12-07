from datetime import date
from uuid import uuid4

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.urls import reverse
from psycopg import Error, sql

from auditoria.models import AcaoAuditoria, LogAuditoria
from identidade.models import Perfil, Servidor, Usuario
from inventario.models import Acao, Estado, Intervencao
from inventario.services import registrar_intervencao
from participacao.models import (
    Notificacao,
    StatusDenuncia,
    StatusEmail,
    TramitacaoDenuncia,
)
from participacao.services import enviar_notificacao, tramitar_denuncia
from tests.factories import (
    ArvoreFactory,
    DenunciaFactory,
    FotoArvoreFactory,
    FotoDenunciaFactory,
    ServidorFactory,
)

pytestmark = pytest.mark.django_db


def impedir_log(acao):
    # A inserção real no PostgreSQL falha após as escritas de negócio.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute(
            sql.SQL(
                "ALTER TABLE auditoria_logauditoria ADD CHECK (tipo_acao <> {}) NOT VALID"
            ).format(sql.Literal(acao.value))
        )


def test_gestao_contas_e_auditoria(admin, tecnico, client):
    log = LogAuditoria.objects.get(id_registro_afetado=str(tecnico.uuid))
    assert log.servidor_id == admin.servidor_id and log.dados_novos == {
        "perfil": "TECNICO",
        "ativo": True,
        "bootstrap": False,
    }
    inicial = LogAuditoria.objects.get(id_registro_afetado=str(admin.uuid))
    assert inicial.dados_novos is not None
    assert inicial.dados_novos["bootstrap"] and inicial.servidor_id == admin.servidor_id
    url = reverse("cadastrar-servidor")
    dados = {
        "nome_completo": "Equipe 2",
        "email": "equipe2@example.org",
        "password": "Senha-forte-para-teste-42",
        "cargo": "Técnico",
        "matricula": "nova",
        "perfil": "TECNICO",
    }
    client.force_login(tecnico)
    assert client.post(url, dados).status_code == 403
    client.force_login(admin)
    resposta = client.post(url, dados)
    assert resposta.status_code == 201
    assert Usuario.objects.get(uuid=resposta.json()["uuid"]).check_password(
        dados["password"]
    )
    impedir_log(AcaoAuditoria.GESTAO_USUARIO)
    with pytest.raises(IntegrityError):
        Usuario.objects.create_user(
            "teste@example.org",
            nome_completo="Equipe",
            servidor=ServidorFactory.build(matricula="rollback"),
            perfil=Perfil.TECNICO,
            autor=admin,
        )
    assert not Usuario.objects.filter(servidor__matricula="rollback").exists()
    assert not Servidor.objects.filter(matricula="rollback").exists()


def test_intervencao_por_http_tecnico_e_rollback(tecnico, cidadao, client):
    arvore = ArvoreFactory.create()
    url = reverse("registrar-intervencao", args=[arvore.uuid])
    dados = {
        "tipo_acao": Acao.PODA,
        "data_intervencao": "2026-01-10",
        "parecer_tecnico": "Poda de manutenção",
        "estado_resultante": Estado.EM_TRATAMENTO,
    }
    assert client.post(url, dados).status_code == 403
    client.force_login(cidadao)
    assert client.post(url, dados).status_code == 403
    with pytest.raises(PermissionDenied):
        registrar_intervencao(
            autor=cidadao,
            arvore_uuid=arvore.uuid,
            tipo_acao=Acao.PODA,
            data_intervencao=date.today(),
            parecer_tecnico="Poda",
            estado_resultante=Estado.EM_TRATAMENTO,
        )
    client.force_login(tecnico)
    assert (
        client.post(url, {**dados, "estado_resultante": Estado.SUPRIMIDA}).status_code
        == 400
    )
    resposta = client.post(url, dados)
    assert resposta.status_code == 201
    log = LogAuditoria.objects.get(tipo_acao=AcaoAuditoria.REGISTRO_INTERVENCAO)
    assert log.servidor_id == tecnico.servidor_id and log.dados_anteriores == {
        "estado": Estado.SAUDAVEL
    }
    assert log.dados_novos is not None
    assert log.dados_novos["intervencao"] == resposta.json()["uuid"]
    impedir_log(AcaoAuditoria.REGISTRO_INTERVENCAO)
    with pytest.raises(IntegrityError):
        registrar_intervencao(
            autor=tecnico,
            arvore_uuid=arvore.uuid,
            tipo_acao=Acao.SUPRESSAO,
            data_intervencao=date.today(),
            parecer_tecnico="Queda",
            estado_resultante=Estado.SUPRIMIDA,
        )
    arvore.refresh_from_db()
    assert (
        arvore.estado_fitossanitario == Estado.EM_TRATAMENTO
        and Intervencao.objects.count() == 1
    )


def test_tramitacao_commit_e_reenvio(
    tecnico, cidadao, client, django_capture_on_commit_callbacks, mocker
):
    denuncia = DenunciaFactory.create(cidadao=cidadao.cidadao)
    url = reverse("tramitar-denuncia", args=[denuncia.uuid])
    dados = {
        "status_novo": StatusDenuncia.EM_ANALISE,
        "parecer_tecnico": "Equipe acionada",
    }
    client.force_login(cidadao)
    assert client.post(url, dados).status_code == 403
    client.force_login(tecnico)
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        resposta = client.post(url, dados)
        assert resposta.status_code == 201
        aviso = Notificacao.objects.get()
        assert aviso.status_envio_email == StatusEmail.PENDENTE and not mail.outbox
    aviso.refresh_from_db()
    assert len(callbacks) == 1 and aviso.status_envio_email == StatusEmail.ENVIADO
    assert mail.outbox[0].to == [cidadao.email]
    log = LogAuditoria.objects.get(tipo_acao=AcaoAuditoria.TRAMITACAO_DENUNCIA)
    assert (
        log.dados_novos is not None
        and log.dados_novos["tramitacao"] == resposta.json()["uuid"]
    )
    enviar_notificacao(aviso.pk)
    assert len(mail.outbox) == 1
    envio = mocker.patch("participacao.services.send_mail", return_value=0)
    with django_capture_on_commit_callbacks(execute=True):
        assert (
            client.post(
                url, {**dados, "status_novo": StatusDenuncia.CONCLUIDA}
            ).status_code
            == 201
        )
    assert Notificacao.objects.filter(status_envio_email=StatusEmail.FALHA).count() == 1
    mocker.stop(envio)
    call_command("reenviar_notificacoes")
    assert len(mail.outbox) == 2 and TramitacaoDenuncia.objects.count() == 2
    assert client.post(url, dados).status_code == 400
    denuncia.refresh_from_db()
    assert denuncia.parecer_final == dados["parecer_tecnico"]


def test_rollback_tramitacao_sem_email(
    tecnico, cidadao, django_capture_on_commit_callbacks
):
    denuncia = DenunciaFactory.create(cidadao=cidadao.cidadao)
    impedir_log(AcaoAuditoria.TRAMITACAO_DENUNCIA)
    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(IntegrityError),
    ):
        tramitar_denuncia(
            autor=tecnico,
            denuncia_uuid=denuncia.uuid,
            status_novo=StatusDenuncia.EM_ANALISE,
            parecer_tecnico="Em análise",
        )
    denuncia.refresh_from_db()
    assert denuncia.status == StatusDenuncia.ABERTA
    assert (
        not callbacks
        and not mail.outbox
        and not Notificacao.objects.exists()
        and not TramitacaoDenuncia.objects.exists()
    )


def test_catalogo_filtros_e_fotos_sem_n_mais_um(client, django_assert_num_queries):
    primeira = ArvoreFactory.create()
    segunda = ArvoreFactory.create()
    foto = FotoArvoreFactory.create(arvore=primeira)
    FotoArvoreFactory.create(arvore=primeira, ativa=False)
    FotoArvoreFactory.create(arvore=segunda)
    with django_assert_num_queries(
        3
    ):  # contagem da página, árvores com FKs e fotos ativas
        assert len(client.get(reverse("arvore-lista")).json()["results"]) == 2
    filtros = {
        "busca": primeira.codigo_identificador,
        "bairro": primeira.bairro.uuid,
        "especie": primeira.especie.uuid,
        "estado": Estado.SAUDAVEL,
    }
    resultado = client.get(reverse("arvore-lista"), filtros).json()["results"]
    assert len(resultado) == 1 and [f["uuid"] for f in resultado[0]["fotos"]] == [
        str(foto.uuid)
    ]
    pagina = client.get("/", filtros).content.decode()
    assert (
        primeira.codigo_identificador in pagina
        and segunda.codigo_identificador not in pagina
    )
    assert (
        client.get(reverse("arvore-lista"), {"bairro": "invalido"}).status_code == 400
    )
    assert client.get("/", {"estado": "invalido"}).status_code == 400


def test_titularidade_anexos_exportacoes_e_indicadores(
    client, tecnico, cidadao, settings, tmp_path
):
    propria = DenunciaFactory.create(cidadao=cidadao.cidadao)
    alheia = DenunciaFactory.create()
    foto = FotoDenunciaFactory.create(denuncia=propria)
    settings.STORAGES = {
        **settings.STORAGES,
        "anexos_denuncias": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path},
        },
    }
    arquivo = tmp_path / foto.url_arquivo
    arquivo.parent.mkdir(parents=True)
    arquivo.write_bytes(b"foto")
    anexo = reverse("anexo-denuncia", args=[propria.uuid, foto.uuid])
    exportacao = reverse("exportar-denuncias")
    assert client.get(anexo).status_code == 403
    client.force_login(cidadao)
    assert [
        d["protocolo"] for d in client.get(reverse("fila-denuncias")).json()["results"]
    ] == [propria.protocolo]
    detalhe = client.get(reverse("detalhe-denuncia", args=[propria.uuid])).json()
    assert detalhe["anexos"] == [
        {"uuid": str(foto.uuid), "texto_alternativo": foto.texto_alternativo}
    ]
    assert b"".join(client.get(anexo).streaming_content) == b"foto"
    assert (
        client.get(reverse("detalhe-denuncia", args=[alheia.uuid])).status_code == 404
    )
    foto_alheia = FotoDenunciaFactory.create(denuncia=alheia)
    assert (
        client.get(
            reverse("anexo-denuncia", args=[alheia.uuid, foto_alheia.uuid])
        ).status_code
        == 404
    )
    assert (
        client.get(
            reverse("anexo-denuncia", args=[propria.uuid, foto_alheia.uuid])
        ).status_code
        == 404
    )
    for rota in [exportacao, reverse("exportar-arvores"), reverse("indicadores")]:
        assert client.get(rota).status_code == 403
    client.force_login(tecnico)
    assert len(client.get(reverse("fila-denuncias")).json()["results"]) == 2
    csv = client.get(exportacao, {"bairro": propria.bairro.uuid}).content.decode()
    assert propria.protocolo in csv and alheia.protocolo not in csv
    assert client.get(reverse("indicadores")).json()["denuncias_por_status"] == [
        {"status": "ABERTA", "total": 2}
    ]
    assert client.get(reverse("exportar-arvores")).status_code == 200


def test_privilegios_efetivos_do_papel_postgres(admin):
    papel = f"arboriza_teste_{uuid4().hex}"
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT rolcreaterole OR rolsuper FROM pg_roles WHERE rolname = current_user"
        )
        if not cursor.fetchone()[0]:
            pytest.skip(
                "A verificação de privilégios exige CREATEROLE no cluster descartável."
            )
        cursor.execute(sql.SQL("CREATE ROLE {}").format(sql.Identifier(papel)))
        call_command("configurar_auditoria", papel)
        call_command("configurar_auditoria", papel, verificar=True)
        cursor.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(papel)))
        cursor.execute("SELECT count(*) FROM auditoria_logauditoria")
        assert cursor.fetchone()[0] == 1
        cursor.execute(
            "INSERT INTO auditoria_logauditoria (servidor_id,tipo_acao,entidade_afetada,id_registro_afetado,criado_em) VALUES (%s,'GESTAO_USUARIO','USUARIO','teste',CURRENT_TIMESTAMP)",
            [admin.servidor_id],
        )
        for operacao in [
            "UPDATE auditoria_logauditoria SET entidade_afetada='outra'",
            "DELETE FROM auditoria_logauditoria",
            "TRUNCATE auditoria_logauditoria",
        ]:
            with pytest.raises(DatabaseError) as erro, transaction.atomic():
                cursor.execute(operacao)
            assert isinstance(erro.value.__cause__, Error)
            assert erro.value.__cause__.sqlstate == "42501"
        cursor.execute("RESET ROLE")
        cursor.execute("SELECT current_user")
        with pytest.raises(CommandError):
            call_command("configurar_auditoria", cursor.fetchone()[0])


@pytest.mark.django_db(transaction=True)
def test_broker_indisponivel_apos_commit(tecnico, cidadao, mocker):
    denuncia = DenunciaFactory.create(cidadao=cidadao.cidadao)
    enfileirar = mocker.patch(
        "participacao.tasks.enviar_email_notificacao.delay",
        side_effect=OSError("Broker indisponível"),
    )
    with transaction.atomic():
        evento = tramitar_denuncia(
            autor=tecnico,
            denuncia_uuid=denuncia.uuid,
            status_novo=StatusDenuncia.EM_ANALISE,
            parecer_tecnico="Triagem",
        )
        enfileirar.assert_not_called()
    aviso = Notificacao.objects.get(tramitacao=evento)
    enfileirar.assert_called_once_with(aviso.pk)
    assert aviso.status_envio_email == StatusEmail.PENDENTE
    denuncia.refresh_from_db()
    assert denuncia.status == StatusDenuncia.EM_ANALISE


def test_parametro_reverte_quando_auditoria_falha(admin):
    from catalogos.services import gravar_parametro
    from tests.factories import BairroFactory

    bairro = BairroFactory.create()
    nome = bairro.nome
    impedir_log(AcaoAuditoria.GESTAO_PARAMETRO)
    with pytest.raises(IntegrityError):
        gravar_parametro(
            autor=admin, tipo="bairros", uuid=bairro.uuid, dados={"nome": "Novo nome"}
        )
    bairro.refresh_from_db()
    assert bairro.nome == nome


def test_moderacao_reverte_quando_auditoria_falha(admin, cidadao):
    from participacao.services import comentar, moderar_comentario

    arvore = ArvoreFactory.create()
    comentario = comentar(autor=cidadao, arvore_uuid=arvore.uuid, texto="Observação")
    impedir_log(AcaoAuditoria.MODERACAO_COMENTARIO)
    with pytest.raises(IntegrityError):
        moderar_comentario(autor=admin, uuid=comentario.uuid, motivo="Revisão")
    comentario.refresh_from_db()
    assert not comentario.oculto and comentario.moderado_em is None


def test_edicao_funcional_reverte_conta_e_servidor(admin, tecnico):
    from identidade.services import editar_servidor

    cargo = tecnico.servidor.cargo
    impedir_log(AcaoAuditoria.GESTAO_USUARIO)
    with pytest.raises(IntegrityError):
        editar_servidor(
            autor=admin,
            uuid=tecnico.uuid,
            alteracoes={"cargo": "Novo cargo", "is_active": False},
        )
    tecnico.refresh_from_db()
    assert tecnico.is_active and tecnico.servidor.cargo == cargo
