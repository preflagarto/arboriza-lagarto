from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import (
    password_validators_help_text_html,
)
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from comum.formularios import adicionar_erros
from participacao.models import Notificacao
from participacao.selectors import denuncias_visiveis

from .selectors import acesso_cidadaos_ativo
from .services import (
    atualizar_perfil,
    cadastrar_cidadao,
    redefinir_senha,
    solicitar_recuperacao,
    validar_cpf,
)


class Entrar(LoginView):
    template_name = "identidade/login.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            acesso_cidadaos_ativo=acesso_cidadaos_ativo(),
            para_denunciar=self.get_redirect_url().startswith(reverse("denunciar")),
            **kwargs,
        )

    def form_valid(self, form):
        resposta = super().form_valid(form)
        self.request.session.set_expiry(None if self.request.POST.get("lembrar") else 0)
        return resposta


AJUDA_TELEFONE = "Com DDD. Exemplo: (79) 99999-9999"


def campo_telefone() -> forms.TextInput:
    return forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"})


def nova_senha(label: str = "Senha", required: bool = True) -> forms.CharField:
    return forms.CharField(
        label=label,
        required=required,
        strip=False,
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )


class Cadastro(forms.Form):
    nome_completo = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        label="E-mail",
        help_text="Exemplo: nome@exemplo.com.br",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    cpf = forms.CharField(
        label="CPF",
        max_length=14,
        help_text="Informe os 11 dígitos, com ou sem pontos e traço.",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}),
    )
    telefone = forms.CharField(
        max_length=30, help_text=AJUDA_TELEFONE, widget=campo_telefone()
    )
    senha = nova_senha()
    aceite = forms.BooleanField(
        label="Autorizo o uso destes dados para identificação e contato sobre minhas denúncias"
    )

    def clean_cpf(self):
        cpf = self.cleaned_data["cpf"].translate(str.maketrans("", "", ".- "))
        try:
            validar_cpf(cpf)
        except ValidationError as erro:
            raise ValidationError(erro.messages) from erro
        return cpf


class PerfilCidadao(forms.Form):
    telefone = forms.CharField(
        max_length=30, help_text=AJUDA_TELEFONE, widget=campo_telefone()
    )
    senha_atual = forms.CharField(
        label="Senha atual",
        help_text="Necessária para salvar qualquer alteração.",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        strip=False,
    )
    nova_senha = nova_senha(label="Nova senha (opcional)", required=False)


class Recuperacao(forms.Form):
    email = forms.EmailField(
        label="E-mail cadastrado",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )


class NovaSenha(forms.Form):
    senha = nova_senha(label="Nova senha")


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
            adicionar_erros(form, erro)
        except IntegrityError:
            form.add_error(None, "Já existe uma conta ativa com estes dados.")
        else:
            messages.success(
                request,
                "Conta criada. Entre com o e-mail e a senha que você cadastrou.",
            )
            destino = reverse("conta-login")
            if seguinte := request.GET.get("next"):
                # A tela de login confere se o destino pertence ao portal.
                destino += "?" + urlencode({"next": seguinte})
            return redirect(destino)
    return render(
        request,
        "portal/form.html",
        {
            "titulo": "Cadastrar conta",
            "botao": "Criar conta",
            "form": form,
            "aviso_privacidade": True,
        },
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
            adicionar_erros(form, erro)
        else:
            update_session_auth_hash(request, conta)
            messages.success(request, "Alterações salvas.")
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
                adicionar_erros(form, erro)
            else:
                messages.success(request, "Senha alterada. Entre com a nova senha.")
                return redirect("conta-login")
        else:
            solicitar_recuperacao(form.cleaned_data["email"])
            mensagem = (
                "Se houver uma conta ativa, enviaremos o link ao e-mail cadastrado."
            )
    resposta = render(
        request,
        "portal/form.html",
        {
            "titulo": "Criar nova senha" if token else "Recuperar senha",
            "botao": "Salvar nova senha" if token else "Enviar link por e-mail",
            "form": form,
            "mensagem": mensagem,
        },
    )
    resposta["Referrer-Policy"] = "no-referrer"
    resposta["Cache-Control"] = "no-store"
    return resposta
