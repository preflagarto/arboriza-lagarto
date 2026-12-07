from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .models import Especie
from .services import gravar_parametro


class FiltrosEspecie(forms.Form):
    busca = forms.CharField(required=False, label="Nome popular, científico ou família")
    origem = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todas"),
            ("nativa", "Nativa"),
            ("exotica", "Exótica"),
            ("indefinida", "Não informada"),
        ],
    )
    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=[("", "Todas"), ("ativa", "Ativas"), ("inativa", "Inativas")],
    )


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
def gerir(request, uuid=None):
    postagem = request.method == "POST"
    if not request.user.is_staff or (
        (postagem or uuid) and not request.user.is_superuser
    ):
        raise PermissionDenied
    atual = get_object_or_404(Especie, uuid=uuid) if uuid else None
    cadastro = CadastroEspecie(request.POST if postagem else None, instance=atual)
    if cadastro.is_valid():
        try:
            especie = gravar_parametro(
                autor=request.user,
                tipo="especies",
                uuid=uuid,
                dados=cadastro.cleaned_data,
            )
        except ValidationError as erro:
            cadastro.add_error(None, " ".join(erro.messages))
        except IntegrityError:
            if (
                not Especie.objects.filter(
                    nome_cientifico=cadastro.cleaned_data["nome_cientifico"]
                )
                .exclude(uuid=uuid)
                .exists()
            ):
                raise
            cadastro.add_error(
                "nome_cientifico", "Este nome científico já está cadastrado."
            )
        else:
            resultado = "atualizada" if uuid else "cadastrada"
            request.session["aviso_especie"] = (
                f"Espécie {resultado}: {especie.nome_popular}."
            )
            return redirect("gestao-especies")

    filtros = FiltrosEspecie(request.GET)
    especies = Especie.objects.order_by("nome_popular", "nome_cientifico")
    if filtros.is_valid():
        if busca := filtros.cleaned_data["busca"]:
            especies = especies.filter(
                Q(nome_popular__icontains=busca)
                | Q(nome_cientifico__icontains=busca)
                | Q(familia_botanica__icontains=busca)
            )
        if origem := filtros.cleaned_data["origem"]:
            especies = especies.filter(
                nativa={"nativa": True, "exotica": False, "indefinida": None}[origem]
            )
        if situacao := filtros.cleaned_data["situacao"]:
            especies = especies.filter(ativo=situacao == "ativa")
    else:
        especies = especies.none()
    pagina = Paginator(especies, 50)
    return render(
        request,
        "catalogos/especies.html",
        {
            "cadastro": cadastro,
            "filtros": filtros,
            "exibir_formulario": uuid is not None
            or postagem
            or request.GET.get("cadastro") == "1",
            "editando": uuid is not None,
            "pagina": pagina.get_page(request.GET.get("page")),
            "aviso": request.session.pop("aviso_especie", ""),
        },
    )
