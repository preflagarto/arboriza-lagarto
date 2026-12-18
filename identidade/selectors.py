from django.db.models import QuerySet

from .models import Usuario


def contas_funcionais() -> QuerySet[Usuario]:
    return (
        Usuario.objects.filter(servidor__isnull=False)
        .select_related("servidor")
        .order_by("nome_completo", "pk")
    )
