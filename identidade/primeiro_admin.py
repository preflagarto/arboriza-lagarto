import hashlib
from secrets import compare_digest

from django import forms
from django.contrib import messages
from django.contrib.auth.password_validation import (
    password_validators_help_text_html,
    validate_password,
)
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from comum.formularios import adicionar_erros

from .models import Perfil, Servidor, Usuario

CHAVE_CONVITE = "identidade:primeiro-administrador"


def resumo(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


class PrimeiroAdministrador(forms.Form):
    codigo = forms.CharField(
        label="Código de instalação",
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )
    nome_completo = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        label="E-mail", widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )
    matricula = forms.CharField(label="Matrícula", max_length=30)
    cargo = forms.CharField(max_length=100)
    senha = forms.CharField(
        strip=False,
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmacao = forms.CharField(
        label="Confirme a senha",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_codigo(self):
        codigo = self.cleaned_data["codigo"]
        esperado = cache.get(CHAVE_CONVITE)
        if not esperado or not compare_digest(resumo(codigo), esperado):
            raise ValidationError("Código inválido ou expirado.")
        return codigo

    def clean(self):
        super().clean()
        dados = self.cleaned_data
        senha = dados.get("senha")
        if senha:
            try:
                validate_password(
                    senha,
                    Usuario(
                        nome_completo=dados.get("nome_completo", ""),
                        email=dados.get("email", ""),
                    ),
                )
            except ValidationError as erro:
                self.add_error("senha", erro)
            if dados.get("confirmacao") != senha:
                self.add_error("confirmacao", "As senhas precisam coincidir.")
        return dados


@sensitive_post_parameters("codigo", "senha", "confirmacao")
@never_cache
@require_http_methods(["GET", "POST"])
def primeiro_administrador(request):
    # O código entregue ao operador autoriza exclusivamente o bootstrap.
    if Usuario.objects.filter(perfil=Perfil.ADMINISTRADOR).exists():
        raise Http404
    form = PrimeiroAdministrador(request.POST if request.method == "POST" else None)
    if form.is_valid():
        dados = form.cleaned_data
        servidor = Servidor.objects.filter(matricula=dados["matricula"]).first()
        if servidor and (
            hasattr(servidor, "usuario") or servidor.cargo != dados["cargo"]
        ):
            form.add_error(
                "matricula", "Confira os dados do registro funcional existente."
            )
        else:
            try:
                Usuario.objects.create_superuser(
                    dados["email"],
                    dados["senha"],
                    nome_completo=dados["nome_completo"],
                    servidor=servidor
                    or Servidor(matricula=dados["matricula"], cargo=dados["cargo"]),
                )
            except ValidationError as erro:
                adicionar_erros(form, erro)
            except IntegrityError:
                form.add_error(
                    None, "Confira se o e-mail e a matrícula já estão cadastrados."
                )
            else:
                cache.delete(CHAVE_CONVITE)
                messages.success(
                    request, "Administrador cadastrado. Entre com o e-mail e a senha."
                )
                return redirect("conta-login")
    return render(
        request,
        "portal/form.html",
        {
            "titulo": "Cadastrar primeiro administrador",
            "botao": "Cadastrar administrador",
            "form": form,
        },
    )
