import hashlib
import secrets
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import connections, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.urls import reverse
from django.utils import timezone

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao

from .models import (
    Cidadao,
    ConfiguracaoCidadaos,
    Perfil,
    Servidor,
    TokenRecuperacaoSenha,
    Usuario,
)
from .permissoes import servidor_responsavel
from .privacidade import indice
from .selectors import acesso_cidadaos_ativo


def validar_cpf(cpf: str) -> None:
    if len(cpf) == 11 and cpf.isascii() and cpf.isdigit() and len(set(cpf)) > 1:
        for tamanho in (9, 10):
            soma = sum(
                int(digito) * (tamanho + 1 - i)
                for i, digito in enumerate(cpf[:tamanho])
            )
            if ((soma * 10) % 11) % 10 != int(cpf[tamanho]):
                break
        else:
            return
    raise ValidationError({"cpf": "Informe um CPF válido com 11 dígitos."})


def criar_usuario(
    *,
    email: str,
    nome_completo: str,
    password: str | None = None,
    perfil: str = Perfil.PUBLICO,
    cidadao: Cidadao | None = None,
    servidor: Servidor | None = None,
    autor: Usuario | None = None,
    using: str = "default",
) -> Usuario:
    """Persiste a especialização e a conta na mesma transação."""
    with transaction.atomic(using=using):
        if (cidadao is not None) != (perfil == Perfil.PUBLICO) or (
            servidor is not None
        ) != (perfil in {Perfil.TECNICO, Perfil.ADMINISTRADOR}):
            raise ValidationError(
                "A especialização deve corresponder ao perfil da conta."
            )
        email = email.strip().casefold()
        cpf_hash = None
        if cidadao is not None:
            if cidadao.pk is not None:
                cidadao = (
                    Cidadao.objects.using(using).select_for_update().get(pk=cidadao.pk)
                )
            validar_cpf(cidadao.cpf)
            cpf_hash = indice("cpf", cidadao.cpf)
            if cidadao.pk is None:
                cidadao.full_clean()
                cidadao.save(using=using)
        responsavel = None
        if servidor is not None:
            if autor is None:
                # Serializa o bootstrap inclusive quando a tabela de contas está vazia.
                with connections[using].cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                        ["arboriza.bootstrap.admin"],
                    )
                if (
                    perfil != Perfil.ADMINISTRADOR
                    or Usuario.objects.using(using)
                    .filter(perfil=Perfil.ADMINISTRADOR)
                    .exists()
                ):
                    raise PermissionDenied(
                        "A criação de servidores exige um administrador responsável."
                    )
            else:
                responsavel = servidor_responsavel(
                    autor, administrador=True, using=using
                )
            if servidor.pk is None:
                servidor.administrador_criador = responsavel
                servidor.full_clean()
                servidor.save(using=using)
            elif responsavel is not None:
                servidor = (
                    Servidor.objects.using(using)
                    .select_for_update()
                    .get(pk=servidor.pk)
                )
                servidor.administrador_criador = responsavel
                servidor.save(using=using, update_fields=["administrador_criador"])
        usuario = Usuario(
            email=email,
            email_hash=indice("email", email),
            nome_completo=nome_completo,
            cpf_hash=cpf_hash,
            perfil=perfil,
            cidadao=cidadao,
            servidor=servidor,
        )
        if autor is not None and password is not None:
            validar_senha("password", password, usuario)
        usuario.set_password(password)
        usuario.full_clean(exclude=["cpf_hash"] if cpf_hash is None else [])
        usuario.save(using=using, force_insert=True)
        if servidor is not None:
            registrar_acao(
                servidor=responsavel or servidor,
                acao=AcaoAuditoria.GESTAO_USUARIO,
                entidade="USUARIO",
                registro=str(usuario.uuid),
                antes=None,
                depois={
                    "perfil": perfil,
                    "ativo": usuario.is_active,
                    "bootstrap": responsavel is None,
                },
                using=using,
            )
        return usuario


def validar_senha(campo: str, senha: str, conta: Usuario) -> None:
    try:
        validate_password(senha, conta)
    except ValidationError as erro:
        raise ValidationError({campo: erro.messages}) from erro


@transaction.atomic
def cadastrar_cidadao(
    *, nome_completo: str, email: str, cpf: str, telefone: str, senha: str
) -> Usuario:
    politica, _ = ConfiguracaoCidadaos.objects.select_for_update().get_or_create(pk=1)
    if not politica.acesso_ativo:
        raise PermissionDenied("O cadastro de contas de cidadão está desativado.")
    validar_senha("senha", senha, Usuario(nome_completo=nome_completo, email=email))
    cidadao = Cidadao(cpf=cpf, telefone=telefone, aceite_lgpd_em=timezone.now())
    return criar_usuario(
        email=email, nome_completo=nome_completo, password=senha, cidadao=cidadao
    )


@transaction.atomic
def atualizar_perfil(
    *, autor: Usuario, telefone: str, senha_atual: str, nova_senha: str = ""
) -> Usuario:
    conta = Usuario.objects.select_for_update().get(pk=autor.pk, is_active=True)
    if conta.cidadao is None or not conta.check_password(senha_atual):
        raise ValidationError(
            {"senha_atual": "Confira a senha atual da conta de cidadão."}
        )
    conta.cidadao.telefone = telefone
    conta.cidadao.full_clean()
    conta.cidadao.save(update_fields=["telefone"])
    if nova_senha:
        validar_senha("nova_senha", nova_senha, conta)
        conta.set_password(nova_senha)
        conta.save(update_fields=["password", "atualizado_em"])
        TokenRecuperacaoSenha.objects.filter(usuario=conta).delete()
    return conta


@transaction.atomic
def solicitar_recuperacao(email: str) -> None:
    conta = (
        Usuario.objects.select_for_update()
        .filter(is_active=True, email_hash=indice("email", email.strip().casefold()))
        .first()
    )
    if conta is None or (
        conta.perfil == Perfil.PUBLICO and not acesso_cidadaos_ativo()
    ):
        return
    token = secrets.token_urlsafe(32)
    TokenRecuperacaoSenha.objects.filter(usuario=conta).delete()
    TokenRecuperacaoSenha.objects.create(
        usuario=conta,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        expira_em=timezone.now() + timedelta(hours=1),
    )
    url = settings.PUBLIC_BASE_URL.rstrip("/") + reverse(
        "redefinir-senha", args=[token]
    )
    transaction.on_commit(
        lambda: send_mail(
            "Recuperação de senha · Arboriza Lagarto",
            f"Para escolher uma nova senha, acesse em até uma hora:\n{url}",
            None,
            [conta.email],
        ),
        robust=True,
    )


@transaction.atomic
def redefinir_senha(token: str, senha: str) -> None:
    tokens = TokenRecuperacaoSenha.objects.filter(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        usado_em__isnull=True,
        expira_em__gt=timezone.now(),
    )
    conta = (
        Usuario.objects.select_for_update()
        .filter(pk__in=tokens.values("usuario_id"), is_active=True)
        .first()
    )
    if (
        conta is None
        or (conta.perfil == Perfil.PUBLICO and not acesso_cidadaos_ativo())
        or not tokens.filter(usuario=conta).update(usado_em=timezone.now())
    ):
        raise ValidationError("Link inválido ou expirado.")
    validar_senha("senha", senha, conta)
    conta.set_password(senha)
    conta.save(update_fields=["password", "atualizado_em"])


@transaction.atomic
def configurar_cidadaos(*, autor: Usuario, acesso_ativo: bool) -> None:
    servidor = servidor_responsavel(autor, administrador=True)
    politica, _ = ConfiguracaoCidadaos.objects.select_for_update().get_or_create(pk=1)
    anterior = politica.acesso_ativo
    if anterior == acesso_ativo:
        return
    politica.acesso_ativo = acesso_ativo
    politica.save(update_fields=["acesso_ativo", "atualizado_em"])
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.GESTAO_PARAMETRO,
        entidade="CONFIGURACAO_CIDADAOS",
        registro=str(politica.uuid),
        antes={"acesso_ativo": anterior},
        depois={"acesso_ativo": acesso_ativo},
    )


@transaction.atomic
def alterar_situacao_cidadao(*, autor: Usuario, uuid: UUID, is_active: bool) -> None:
    servidor = servidor_responsavel(autor, administrador=True)
    conta = Usuario.objects.select_for_update().get(uuid=uuid, perfil=Perfil.PUBLICO)
    anterior = conta.is_active
    if anterior == is_active:
        return
    conta.is_active = is_active
    conta.full_clean()
    conta.save(update_fields=["is_active", "atualizado_em"])
    if not is_active:
        TokenRecuperacaoSenha.objects.filter(usuario=conta).delete()
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.GESTAO_USUARIO,
        entidade="USUARIO",
        registro=str(conta.uuid),
        antes={"perfil": conta.perfil, "ativo": anterior},
        depois={"perfil": conta.perfil, "ativo": is_active},
    )


@transaction.atomic
def remover_usuario(*, autor: Usuario, uuid: UUID) -> None:
    # A edição e a remoção bloqueiam as contas na mesma ordem.
    list(
        Usuario.objects.filter(Q(pk=autor.pk) | Q(uuid=uuid))
        .order_by("pk")
        .select_for_update()
        .values_list("pk", flat=True)
    )
    responsavel = servidor_responsavel(autor, administrador=True)
    conta = Usuario.objects.get(uuid=uuid)
    if conta.pk == autor.pk:
        raise PermissionDenied("Você não pode remover sua própria conta.")

    especializacao: Cidadao | Servidor
    if conta.cidadao_id is not None:
        especializacao = Cidadao.objects.select_for_update().get(pk=conta.cidadao_id)
    else:
        assert conta.servidor_id is not None
        especializacao = Servidor.objects.select_for_update().get(pk=conta.servidor_id)
    anterior = {"perfil": conta.perfil, "ativo": conta.is_active}
    try:
        conta.delete()
        especializacao.delete()
    except ProtectedError as erro:
        raise ValidationError(
            "Esta conta tem registros vinculados. Desative a conta para bloquear o acesso."
        ) from erro
    registrar_acao(
        servidor=responsavel,
        acao=AcaoAuditoria.GESTAO_USUARIO,
        entidade="USUARIO",
        registro=str(uuid),
        antes=anterior,
        depois={"removido": True},
    )


@transaction.atomic
def editar_servidor(*, autor: Usuario, uuid: UUID, alteracoes: dict) -> Usuario:
    # A mesma ordem de bloqueio vale quando dois administradores editam um ao outro.
    list(
        Usuario.objects.filter(Q(pk=autor.pk) | Q(uuid=uuid, servidor__isnull=False))
        .order_by("pk")
        .select_for_update()
        .values_list("pk", flat=True)
    )
    responsavel = servidor_responsavel(autor, administrador=True)
    conta = Usuario.objects.select_for_update().get(uuid=uuid, servidor__isnull=False)
    servidor = conta.servidor
    assert servidor is not None
    anterior = {
        "perfil": conta.perfil,
        "ativo": conta.is_active,
        "nome_completo": conta.nome_completo,
        "cargo": servidor.cargo,
        "matricula": servidor.matricula,
    }
    for campo in ("nome_completo", "perfil", "is_active"):
        if campo in alteracoes:
            setattr(conta, campo, alteracoes[campo])
    if conta.perfil not in (Perfil.TECNICO, Perfil.ADMINISTRADOR):
        raise ValidationError("Perfil funcional inválido.")
    if conta.pk == autor.pk and (not conta.is_active or not conta.is_superuser):
        raise ValidationError(
            "Você deve manter sua própria conta ativa como administrador."
        )
    email_alterado = False
    if "email" in alteracoes:
        email = alteracoes["email"].strip().casefold()
        email_alterado = conta.email != email
        conta.email = email
        conta.email_hash = indice("email", email)
    if email_alterado or not conta.is_active:
        TokenRecuperacaoSenha.objects.filter(usuario=conta).delete()
    for campo in ("cargo", "matricula"):
        if campo in alteracoes:
            setattr(servidor, campo, alteracoes[campo])
    servidor.full_clean()
    servidor.save()
    conta.full_clean(exclude=["cpf_hash"])
    conta.save()
    registrar_acao(
        servidor=responsavel,
        acao=AcaoAuditoria.GESTAO_USUARIO,
        entidade="USUARIO",
        registro=str(conta.uuid),
        antes=anterior,
        depois={
            "perfil": conta.perfil,
            "ativo": conta.is_active,
            "nome_completo": conta.nome_completo,
            "cargo": servidor.cargo,
            "matricula": servidor.matricula,
            "email_alterado": email_alterado,
        },
    )
    return conta
