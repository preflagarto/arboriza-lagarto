from django.db.models import QuerySet

from .models import Arvore


def arvores_publicas() -> QuerySet[Arvore]:
    return Arvore.objects.select_related("especie", "bairro").order_by(
        "codigo_identificador"
    )
