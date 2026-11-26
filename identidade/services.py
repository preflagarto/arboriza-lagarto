from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Cidadao, Perfil, Servidor, Usuario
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
        if servidor is not None and servidor.pk is None:
            servidor.full_clean()
            servidor.save(using=using)
        usuario = Usuario(
            email=email,
            email_hash=indice("email", email),
            nome_completo=nome_completo,
            cpf_hash=cpf_hash,
            perfil=perfil,
            cidadao=cidadao,
            servidor=servidor,
        )
        usuario.set_password(password)
        usuario.full_clean(exclude=["cpf_hash"] if cpf_hash is None else [])
        usuario.save(using=using, force_insert=True)
        return usuario
