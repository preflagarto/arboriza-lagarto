from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import Especie
from .services import gravar_parametro


class CadastroEspecie(forms.ModelForm):
    class Meta:
        model = Especie
        fields = (
            "nome_popular",
            "nome_cientifico",
            "familia_botanica",
            "nativa",
            "descricao_botanica",
            "ativo",
        )
        labels = {
            "nome_cientifico": "Nome científico",
            "familia_botanica": "Família botânica",
            "nativa": "Espécie nativa?",
            "descricao_botanica": "Descrição botânica",
            "ativo": "Disponível para cadastro de árvores",
        }


@login_required
@require_http_methods(["GET", "POST"])
def gerir(request):
    postagem = request.method == "POST"
    if not request.user.is_staff or (postagem and not request.user.is_superuser):
        raise PermissionDenied
    cadastro = CadastroEspecie(request.POST if postagem else None)
    if cadastro.is_valid():
        try:
            especie = gravar_parametro(
                autor=request.user, tipo="especies", dados=cadastro.cleaned_data
            )
        except ValidationError as erro:
            cadastro.add_error(None, " ".join(erro.messages))
        except IntegrityError:
            if not Especie.objects.filter(
                nome_cientifico=cadastro.cleaned_data["nome_cientifico"]
            ).exists():
                raise
            cadastro.add_error(
                "nome_cientifico", "Este nome científico já está cadastrado."
            )
        else:
            request.session["aviso_especie"] = (
                f"Espécie cadastrada: {especie.nome_popular}."
            )
            return redirect("gestao-especies")

    pagina = Paginator(Especie.objects.order_by("nome_popular", "nome_cientifico"), 50)
    return render(
        request,
        "catalogos/especies.html",
        {
            "cadastro": cadastro,
            "pagina": pagina.get_page(request.GET.get("page")),
            "aviso": request.session.pop("aviso_especie", ""),
        },
    )
