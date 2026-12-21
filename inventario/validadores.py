from django.core.exceptions import ValidationError

from catalogos.models import CondicaoFitossanitaria


def validar_condicao(codigo: str) -> None:
    if not CondicaoFitossanitaria.objects.filter(codigo=codigo).exists():
        raise ValidationError("Selecione uma condição fitossanitária cadastrada.")
