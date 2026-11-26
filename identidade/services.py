from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connections, transaction

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao

from .models import Cidadao, Perfil, Servidor, Usuario
from .permissoes import servidor_responsavel
from .privacidade import indice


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
    raise ValidationError("Informe um CPF válido com 11 dígitos.")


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
            validate_password(password, usuario)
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
