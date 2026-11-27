from django import forms
from rest_framework.exceptions import ValidationError


def filtros_validados(formulario: forms.Form) -> dict:
    if not formulario.is_valid():
        raise ValidationError(
            {
                campo: [str(erro) for erro in erros]
                for campo, erros in formulario.errors.items()
            }
        )
    return formulario.cleaned_data
