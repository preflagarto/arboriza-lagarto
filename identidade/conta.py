from django import forms
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from participacao.models import Notificacao
from participacao.selectors import denuncias_visiveis

from .selectors import acesso_cidadaos_ativo
from .services import (
    atualizar_perfil,
    cadastrar_cidadao,
    redefinir_senha,
    solicitar_recuperacao,
)


class Entrar(LoginView):
    template_name = "identidade/login.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            acesso_cidadaos_ativo=acesso_cidadaos_ativo(), **kwargs
        )

    def form_valid(self, form):
        resposta = super().form_valid(form)
        self.request.session.set_expiry(None if self.request.POST.get("lembrar") else 0)
        return resposta


class Cadastro(forms.Form):
    nome_completo = forms.CharField(max_length=150)
    email = forms.EmailField(label="E-mail")
    cpf = forms.RegexField(r"^[0-9]{11}$", label="CPF (11 dígitos)")
    telefone = forms.CharField(max_length=30)
    senha = forms.CharField(widget=forms.PasswordInput, strip=False)
    aceite = forms.BooleanField(
        label="Autorizo o uso destes dados para identificação e contato sobre minhas solicitações."
    )


class PerfilCidadao(forms.Form):
    telefone = forms.CharField(max_length=30)
    senha_atual = forms.CharField(widget=forms.PasswordInput, strip=False)
    nova_senha = forms.CharField(
        widget=forms.PasswordInput, strip=False, required=False
    )


class Recuperacao(forms.Form):
    email = forms.EmailField(label="E-mail cadastrado")


class NovaSenha(forms.Form):
    senha = forms.CharField(widget=forms.PasswordInput, strip=False)


@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def cadastrar(request):
    if not acesso_cidadaos_ativo():
        raise PermissionDenied("O cadastro de contas de cidadão está desativado.")
    form = Cadastro(request.POST if request.method == "POST" else None)
    if form.is_valid():
        dados = dict(form.cleaned_data)
        dados.pop("aceite")
        try:
            cadastrar_cidadao(**dados)
        except ValidationError as erro:
            form.add_error(None, " ".join(erro.messages))
        except IntegrityError:
            form.add_error(None, "Já existe uma conta ativa com estes dados.")
        else:
            return redirect("conta-login")
    return render(
        request, "portal/form.html", {"titulo": "Cadastrar conta", "form": form}
    )


@login_required
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def perfil(request):
    usuario = request.user
    if not usuario.cidadao:
        if request.method == "POST":
            raise PermissionDenied
        return redirect("painel-equipe")
    form = PerfilCidadao(
        request.POST if request.method == "POST" else None,
        initial={"telefone": usuario.cidadao.telefone},
    )
    if form.is_valid():
        try:
            conta = atualizar_perfil(autor=usuario, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, " ".join(erro.messages))
        else:
            update_session_auth_hash(request, conta)
            return redirect("minha-conta")
    return render(
        request,
        "portal/conta.html",
        {
            "form": form,
            "denuncias": denuncias_visiveis(usuario),
            "avisos": Notificacao.objects.filter(cidadao=usuario.cidadao).order_by(
                "-criado_em"
            ),
        },
    )


@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def recuperar(request, token=None):
    dados = request.POST if request.method == "POST" else None
    form = NovaSenha(dados) if token else Recuperacao(dados)
    mensagem = ""
    if form.is_valid():
        if token:
            try:
                redefinir_senha(token, form.cleaned_data["senha"])
            except ValidationError as erro:
                form.add_error(None, " ".join(erro.messages))
            else:
                return redirect("conta-login")
        else:
            solicitar_recuperacao(form.cleaned_data["email"])
            mensagem = (
                "Se houver uma conta ativa, enviaremos o link ao e-mail cadastrado."
            )
    resposta = render(
        request,
        "portal/form.html",
        {"titulo": "Recuperar senha", "form": form, "mensagem": mensagem},
    )
    resposta["Referrer-Policy"] = "no-referrer"
    resposta["Cache-Control"] = "no-store"
    return resposta
