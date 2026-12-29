from django import forms

from catalogos.selectors import opcoes_fitossanitarias

AJUDA_LATITUDE = "Preenchida pelo mapa. Exemplo: -10.917000"
AJUDA_LONGITUDE = "Preenchida pelo mapa. Exemplo: -37.670000"


def opcoes_filtro_estado() -> list[tuple[str, str]]:
    return [("", "Todos"), *opcoes_fitossanitarias()]


class FiltrosCatalogo(forms.Form):
    nativas = forms.BooleanField(required=False, label="Somente espécies nativas")
    busca = forms.CharField(required=False, max_length=255)
    bairro = forms.UUIDField(required=False)
    especie = forms.UUIDField(required=False, label="Espécie")
    estado = forms.ChoiceField(required=False, choices=opcoes_filtro_estado)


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
    return form
