from django import forms

from .models import Estado


class FiltrosCatalogo(forms.Form):
    busca = forms.CharField(required=False, max_length=255)
    bairro = forms.UUIDField(required=False)
    especie = forms.UUIDField(required=False)
    estado = forms.ChoiceField(required=False, choices=Estado.choices)
