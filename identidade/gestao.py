from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from comum.formularios import adicionar_erros

from .models import Perfil, Servidor, Usuario
from .permissoes import administrador_requerido
from .selectors import acesso_cidadaos_ativo
from .services import (
    alterar_situacao_cidadao,
    configurar_cidadaos,
    criar_usuario,
    editar_servidor,
    remover_usuario,
)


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
    perfil = forms.ChoiceField(
        choices=[
            ("", "Todos"),
            (Perfil.PUBLICO, "Cidadão"),
            (Perfil.TECNICO, Perfil.TECNICO.label),
            (Perfil.ADMINISTRADOR, Perfil.ADMINISTRADOR.label),
        ],
        required=False,
    )


class AcessoCidadaos(forms.Form):
    acesso_ativo = forms.BooleanField(
        label="Permitir cadastro e login de cidadãos",
        required=False,
        widget=forms.CheckboxInput(
            attrs={"role": "switch", "aria-describedby": "descricao-acesso-cidadaos"}
        ),
    )


class SituacaoCidadao(forms.Form):
    is_active = forms.BooleanField(label="Conta ativa", required=False)


@administrador_requerido
@require_http_methods(["GET", "POST"])
def usuarios(request):
    acesso = AcessoCidadaos(
        request.POST if request.method == "POST" else None,
        initial={"acesso_ativo": acesso_cidadaos_ativo()},
    )
    if acesso.is_valid():
        configurar_cidadaos(autor=request.user, **acesso.cleaned_data)
        messages.success(request, "Acesso de cidadãos atualizado.")
        return redirect("configuracoes-usuarios")
    contas = Usuario.objects.select_related("servidor").order_by("nome_completo", "pk")
    filtros = FiltrosUsuarios(request.GET)
    valido = filtros.is_valid()
    if not valido:
        contas = contas.none()
    else:
        if nome := filtros.cleaned_data["nome"]:
            contas = contas.filter(nome_completo__icontains=nome)
        if perfil := filtros.cleaned_data["perfil"]:
            contas = contas.filter(perfil=perfil)
    return render(
        request,
        "identidade/usuarios.html",
        {
            "filtros": filtros,
            "acesso": acesso,
            "pagina": Paginator(contas, 50).get_page(request.GET.get("page")),
        },
        status=200 if valido else 400,
    )


@administrador_requerido
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def usuario(request, uuid=None):
    dados = request.POST if request.method == "POST" else None
    conta = None
    cidadao = None
    if uuid:
        conta = get_object_or_404(Usuario.objects.select_related("servidor"), uuid=uuid)
        if conta.perfil == Perfil.PUBLICO:
            cidadao = conta
            form: forms.Form = SituacaoCidadao(
                dados, initial={"is_active": conta.is_active}
            )
        else:
            servidor = conta.servidor
            assert servidor is not None
            form = AlterarServidor(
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
            if cidadao is not None:
                alterar_situacao_cidadao(
                    autor=request.user, uuid=cidadao.uuid, **form.cleaned_data
                )
            elif uuid:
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
            adicionar_erros(form, erro)
        except IntegrityError as erro:
            if getattr(erro.__cause__, "sqlstate", None) != "23505":
                raise
            form.add_error(
                None,
                "Já existe uma conta ativa com esse e-mail ou CPF."
                if cidadao is not None
                else "Já existe uma conta com essa matrícula ou uma conta ativa com esse e-mail.",
            )
        else:
            messages.success(
                request, "Conta atualizada." if uuid else "Usuário cadastrado."
            )
            return redirect("configuracoes-usuarios")
    return render(
        request,
        "identidade/usuario.html",
        {"form": form, "editando": bool(uuid), "cidadao": cidadao, "conta": conta},
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def remover(request, uuid):
    conta = get_object_or_404(Usuario, uuid=uuid)
    if conta.pk == request.user.pk:
        raise PermissionDenied("Você não pode remover sua própria conta.")

    form = forms.Form(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            remover_usuario(autor=request.user, uuid=uuid)
        except Usuario.DoesNotExist as erro:
            raise Http404 from erro
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, "Usuário removido.")
            return redirect("configuracoes-usuarios")
    return render(
        request,
        "identidade/remover_usuario.html",
        {"form": form, "conta": conta},
        status=409 if form.errors else 200,
    )
