from __future__ import annotations

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import validate_email
from django.db import models

from comum.models import RegistroDatado, RegistroPublico

from .privacidade import TextoProtegido, indice


class Perfil(models.TextChoices):
    PUBLICO = "PUBLICO", "Público"
    TECNICO = "TECNICO", "Técnico"
    ADMINISTRADOR = "ADMINISTRADOR", "Administrador"


class Cidadao(RegistroPublico):
    cpf = TextoProtegido(max_length=11)
    telefone = TextoProtegido(max_length=30)
    aceite_lgpd_em = models.DateTimeField()


class ConfiguracaoCidadaos(RegistroDatado):
    acesso_ativo = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(pk=1), name="configuracao_cidadaos_unica"
            )
        ]


class Servidor(RegistroPublico):
    matricula = models.CharField(max_length=30, unique=True)
    cargo = models.CharField(max_length=100)
    administrador_criador = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True
    )


class UsuarioManager(BaseUserManager["Usuario"]):
    def get_by_natural_key(self, username: str | None) -> Usuario:
        return self.get(
            email_hash=indice("email", (username or "").strip().casefold()),
            is_active=True,
        )

    async def aget_by_natural_key(self, username: str | None) -> Usuario:
        return await self.aget(
            email_hash=indice("email", (username or "").strip().casefold()),
            is_active=True,
        )

    def create_user(self, email: str, password: str | None = None, **campos) -> Usuario:
        from .services import criar_usuario

        return criar_usuario(email=email, password=password, using=self.db, **campos)

    def create_superuser(
        self, email: str, password: str | None = None, **campos
    ) -> Usuario:
        # createsuperuser passa a chave do perfil funcional selecionado.
        servidor = campos.pop("servidor")
        if not isinstance(servidor, Servidor):
            servidor = Servidor.objects.using(self.db).get(pk=servidor)
        return self.create_user(
            email, password, perfil=Perfil.ADMINISTRADOR, servidor=servidor, **campos
        )


class Usuario(AbstractBaseUser, RegistroDatado):
    nome_completo = models.CharField(max_length=150)
    email = TextoProtegido(max_length=254, validators=[validate_email])
    email_hash = models.CharField(max_length=64, editable=False)
    cpf_hash = models.CharField(max_length=64, null=True, editable=False)
    perfil = models.CharField(max_length=20, choices=Perfil)
    is_active = models.BooleanField(default=True)
    # A conta aponta para sua especialização para que um CHECK local garanta
    # exatamente um perfil, inclusive durante inserções concorrentes.
    cidadao = models.OneToOneField(
        Cidadao, on_delete=models.PROTECT, null=True, blank=True
    )
    servidor = models.OneToOneField(
        Servidor, on_delete=models.PROTECT, null=True, blank=True
    )
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome_completo", "servidor"]
    objects = UsuarioManager()

    @property
    def is_staff(self) -> bool:
        return self.perfil in (Perfil.TECNICO, Perfil.ADMINISTRADOR)

    @property
    def is_superuser(self) -> bool:
        return self.perfil == Perfil.ADMINISTRADOR

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["email_hash"],
                condition=models.Q(is_active=True),
                name="usuario_email_ativo_unico",
            ),
            models.UniqueConstraint(
                fields=["cpf_hash"],
                condition=models.Q(is_active=True, cpf_hash__isnull=False),
                name="usuario_cpf_ativo_unico",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    perfil=Perfil.PUBLICO,
                    cidadao__isnull=False,
                    servidor__isnull=True,
                    cpf_hash__isnull=False,
                )
                | models.Q(
                    perfil__in=[Perfil.TECNICO, Perfil.ADMINISTRADOR],
                    servidor__isnull=False,
                    cidadao__isnull=True,
                    cpf_hash__isnull=True,
                ),
                name="usuario_especializacao_exclusiva",
            ),
        ]


class TokenRecuperacaoSenha(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expira_em = models.DateTimeField()
    usado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
