from django.contrib.auth.backends import BaseBackend
from django.http import HttpRequest

from .models import Perfil, Usuario
from .selectors import acesso_cidadaos_ativo


def permite_acesso(usuario: Usuario) -> bool:
    return usuario.perfil != Perfil.PUBLICO or acesso_cidadaos_ativo()


class EmailBackend(BaseBackend):
    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs,
    ) -> Usuario | None:
        email = username or kwargs.get("email")
        if not email or password is None:
            return None
        try:
            usuario = Usuario.objects.get_by_natural_key(email)
        except Usuario.DoesNotExist:
            # Executar o mesmo hash de senha também para um e-mail desconhecido.
            Usuario().set_password(password)
            return None
        if usuario.check_password(password) and permite_acesso(usuario):
            return usuario
        return None

    def get_user(self, user_id: int) -> Usuario | None:
        usuario = Usuario.objects.filter(pk=user_id, is_active=True).first()
        return usuario if usuario is not None and permite_acesso(usuario) else None
