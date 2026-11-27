from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import env, postgres

SECRET_KEY = env.str("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
DADOS_KEY = env.str("ARBORIZA_DADOS_KEY")
INDICE_KEY = env.str("ARBORIZA_INDICE_KEY")
DATABASES = postgres(env.str("DATABASE_URL"))
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
PUBLIC_BASE_URL = env.str(
    "PUBLIC_BASE_URL", default=f"https://{next(iter(ALLOWED_HOSTS), '')}"
)

origem_publica = urlsplit(PUBLIC_BASE_URL)
if (
    origem_publica.scheme != "https"
    or not origem_publica.hostname
    or "*" in origem_publica.netloc
    or origem_publica.hostname.startswith(".")
    or origem_publica.username is not None
    or origem_publica.path not in ("", "/")
    or origem_publica.query
    or origem_publica.fragment
):
    raise ImproperlyConfigured("Informe a origem HTTPS do portal em PUBLIC_BASE_URL.")

# O proxy HTTPS do Compose sobrescreve o cabeçalho e é a única entrada pública.
if env.bool("DJANGO_PROXY_HTTPS", default=False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
