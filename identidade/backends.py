from django.contrib.auth.backends import BaseBackend
from django.http import HttpRequest

from .models import Usuario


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
        return usuario if usuario.check_password(password) else None

    def get_user(self, user_id: int) -> Usuario | None:
        return Usuario.objects.filter(pk=user_id, is_active=True).first()
