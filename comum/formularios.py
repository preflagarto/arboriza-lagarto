from django import forms
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError


def adicionar_erros(formulario: forms.BaseForm, erro: ValidationError) -> None:
    """Associa os erros de um serviço aos campos existentes no formulário."""
    if not hasattr(erro, "error_dict"):
        formulario.add_error(None, " ".join(erro.messages))
        return
    for campo, mensagens in erro.message_dict.items():
        destino = campo if campo in formulario.fields else None
        if campo == NON_FIELD_ERRORS:
            destino = None
        formulario.add_error(destino, " ".join(mensagens))
