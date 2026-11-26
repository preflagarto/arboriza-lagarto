from .base import *  # noqa: F403
from .base import env, postgres

SECRET_KEY = "chave-descartavel-do-pytest"
DADOS_KEY = "bG9jYWwtZGVzZW52b2x2aW1lbnRvMDEyMzQ1Njc4OTA="
INDICE_KEY = "indice-descartavel-do-pytest"
DATABASES = postgres(env.str("TEST_DATABASE_URL", default="postgresql:///arboriza"))
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
