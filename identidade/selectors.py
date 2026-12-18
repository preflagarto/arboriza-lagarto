from django.db.models import QuerySet

from .models import ConfiguracaoCidadaos, Usuario


def acesso_cidadaos_ativo() -> bool:
    return not ConfiguracaoCidadaos.objects.filter(pk=1, acesso_ativo=False).exists()


def contas_funcionais() -> QuerySet[Usuario]:
    return (
        Usuario.objects.filter(servidor__isnull=False)
        .select_related("servidor")
        .order_by("nome_completo", "pk")
    )
