from django import forms

from .models import Estado


class FiltrosCatalogo(forms.Form):
    nativas = forms.BooleanField(required=False, label="Somente espécies nativas")
    busca = forms.CharField(required=False, max_length=255)
    bairro = forms.UUIDField(required=False)
    especie = forms.UUIDField(required=False)
    estado = forms.ChoiceField(required=False, choices=Estado.choices)


def filtros_visuais(dados):
    from catalogos.models import Bairro, Especie

    form = FiltrosCatalogo(dados)
    for campo, opcoes in (
        ("bairro", Bairro.objects.order_by("nome").values_list("uuid", "nome")),
        (
            "especie",
            Especie.objects.order_by("nome_popular").values_list(
                "uuid", "nome_popular"
            ),
        ),
    ):
        form.fields[campo].widget = forms.Select(choices=[("", "Todos"), *opcoes])
    form.fields["estado"].widget = forms.Select(
        choices=[("", "Todos"), *Estado.choices]
    )
    return form
