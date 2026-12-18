from django import forms
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_safe

from .models import Perfil, Servidor
from .permissoes import administrador_requerido
from .selectors import contas_funcionais
from .services import criar_usuario, editar_servidor


class DadosServidor(forms.Form):
    nome_completo = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail", max_length=254)
    cargo = forms.CharField(max_length=100)
    matricula = forms.CharField(label="Matrícula", max_length=30)
    perfil = forms.ChoiceField(
        choices=[
            (perfil.value, perfil.label)
            for perfil in (Perfil.TECNICO, Perfil.ADMINISTRADOR)
        ]
    )


class NovoServidor(DadosServidor):
    password = forms.CharField(
        label="Senha inicial",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        max_length=128,
        strip=False,
    )


class AlterarServidor(DadosServidor):
    is_active = forms.BooleanField(label="Conta ativa", required=False)


class FiltrosUsuarios(forms.Form):
    nome = forms.CharField(max_length=150, required=False, label="Nome")


@administrador_requerido
@require_safe
def usuarios(request):
    contas = contas_funcionais()
    filtros = FiltrosUsuarios(request.GET)
    valido = filtros.is_valid()
    if not valido:
        contas = contas.none()
    elif filtros.cleaned_data["nome"]:
        contas = contas.filter(nome_completo__icontains=filtros.cleaned_data["nome"])
    return render(
        request,
        "identidade/usuarios.html",
        {
            "filtros": filtros,
            "pagina": Paginator(contas, 50).get_page(request.GET.get("page")),
        },
        status=200 if valido else 400,
    )


@administrador_requerido
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def usuario(request, uuid=None):
    dados = request.POST if request.method == "POST" else None
    if uuid:
        conta = get_object_or_404(contas_funcionais(), uuid=uuid)
        servidor = conta.servidor
        assert servidor is not None
        form: forms.Form = AlterarServidor(
            dados,
            initial={
                "nome_completo": conta.nome_completo,
                "email": conta.email,
                "cargo": servidor.cargo,
                "matricula": servidor.matricula,
                "perfil": conta.perfil,
                "is_active": conta.is_active,
            },
        )
    else:
        form = NovoServidor(dados)
    if form.is_valid():
        try:
            if uuid:
                editar_servidor(
                    autor=request.user, uuid=uuid, alteracoes=form.cleaned_data
                )
            else:
                campos = form.cleaned_data.copy()
                servidor = Servidor(
                    cargo=campos.pop("cargo"), matricula=campos.pop("matricula")
                )
                criar_usuario(autor=request.user, servidor=servidor, **campos)
        except ValidationError as erro:
            form.add_error(None, " ".join(erro.messages))
        except IntegrityError as erro:
            if getattr(erro.__cause__, "sqlstate", None) != "23505":
                raise
            form.add_error(
                None,
                "Já existe uma conta com essa matrícula ou uma conta ativa com esse e-mail.",
            )
        else:
            return redirect("configuracoes-usuarios")
    return render(
        request, "identidade/usuario.html", {"form": form, "editando": bool(uuid)}
    )
