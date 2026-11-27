import pytest

from identidade.models import Perfil, Usuario
from tests.factories import CidadaoFactory, ServidorFactory


@pytest.fixture
def admin():
    return Usuario.objects.create_superuser(
        "admin@example.org", nome_completo="Admin", servidor=ServidorFactory.build()
    )


@pytest.fixture
def tecnico(admin):
    return Usuario.objects.create_user(
        "equipe@example.org",
        nome_completo="Equipe",
        servidor=ServidorFactory.build(),
        perfil=Perfil.TECNICO,
        autor=admin,
    )


@pytest.fixture
def cidadao():
    return Usuario.objects.create_user(
        "cidadao@example.org", nome_completo="Cidadão", cidadao=CidadaoFactory.build()
    )
