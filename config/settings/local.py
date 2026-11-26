from .base import *  # noqa: F403
from .base import env, postgres

DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"]
)
SECRET_KEY = env.str(
    "DJANGO_SECRET_KEY", default="django-insecure-apenas-desenvolvimento"
)
DATABASES = postgres(env.str("DATABASE_URL", default="postgresql:///arboriza"))
# Constantes locais servem apenas a bases descartáveis de desenvolvimento.
DADOS_KEY = env.str(
    "ARBORIZA_DADOS_KEY", default="bG9jYWwtZGVzZW52b2x2aW1lbnRvMDEyMzQ1Njc4OTA="
)
INDICE_KEY = env.str("ARBORIZA_INDICE_KEY", default="apenas-desenvolvimento-indice")
