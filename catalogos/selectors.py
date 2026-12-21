from django.db.models import QuerySet

from .models import CondicaoFitossanitaria


def condicoes_fitossanitarias() -> QuerySet[CondicaoFitossanitaria]:
    return CondicaoFitossanitaria.objects.all()


def opcoes_fitossanitarias() -> list[tuple[str, str]]:
    return list(condicoes_fitossanitarias().values_list("codigo", "nome"))
