from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from comum.formularios import adicionar_erros
from identidade.permissoes import administrador_requerido

from .models import CondicaoFitossanitaria
from .selectors import condicoes_fitossanitarias
from .services import adicionar_condicao


class NovaCondicao(forms.ModelForm):
    class Meta:
        model = CondicaoFitossanitaria
        fields = ("codigo", "nome")
        labels = {"codigo": "Código", "nome": "Nome da condição"}
        help_texts = {"codigo": "Exemplo: INFESTADA. O código é permanente."}


@administrador_requerido
@require_http_methods(["GET", "POST"])
def condicoes(request):
    form = NovaCondicao(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            adicionar_condicao(autor=request.user, **form.cleaned_data)
        except ValidationError as erro:
            adicionar_erros(form, erro)
        except IntegrityError as erro:
            if getattr(erro.__cause__, "sqlstate", None) != "23505":
                raise
            form.add_error(None, "Já existe uma condição com esse código ou nome.")
        else:
            messages.success(request, "Condição cadastrada.")
            return redirect("configuracoes-condicoes")
    return render(
        request,
        "catalogos/condicoes.html",
        {"form": form, "condicoes": condicoes_fitossanitarias()},
    )
