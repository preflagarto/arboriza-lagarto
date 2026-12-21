import csv
from io import TextIOWrapper

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .models import Bairro
from .services import gravar_parametro


class Cadastro(forms.ModelForm):
    class Meta:
        model = Bairro
        fields = ("nome", "tipo_localidade", "ativo")
        labels = {"tipo_localidade": "Tipo de localidade"}


class Importacao(forms.Form):
    arquivo = forms.FileField(label="Arquivo CSV")


class Filtros(forms.Form):
    nome = forms.CharField(required=False, label="Por nome")
    bairro = forms.ModelChoiceField(
        Bairro.objects.order_by("nome"),
        to_field_name="uuid",
        required=False,
        label="Por bairro",
        empty_label="Todos os bairros",
    )

    situacao = forms.ChoiceField(
        required=False,
        label="Situação",
        choices=[("", "Todos"), ("ativo", "Ativos"), ("inativo", "Inativos")],
    )


@login_required
@require_safe
def listar(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    filtros = Filtros(request.GET)
    bairros = Bairro.objects.order_by("nome")
    if filtros.is_valid():
        if nome := filtros.cleaned_data["nome"]:
            bairros = bairros.filter(nome__icontains=nome)
        if bairro := filtros.cleaned_data["bairro"]:
            bairros = bairros.filter(pk=bairro.pk)
        if situacao := filtros.cleaned_data["situacao"]:
            bairros = bairros.filter(ativo=situacao == "ativo")
    else:
        bairros = bairros.none()
    return render(
        request,
        "catalogos/bairros.html",
        {
            "filtros": filtros,
            "pagina": Paginator(bairros, 50).get_page(request.GET.get("page")),
            "aviso": request.session.pop("aviso_bairros", ""),
        },
    )


@transaction.atomic
def importar(arquivo, autor):
    with TextIOWrapper(arquivo.file, encoding="utf-8-sig", newline="") as texto:
        cabecalho = texto.readline()
        leitor = csv.reader(
            texto, delimiter=";" if ";" in cabecalho else ",", strict=True
        )
        colunas = [
            campo.strip() for campo in cabecalho.strip().split(leitor.dialect.delimiter)
        ]
        if (
            "nome" not in colunas
            or len(set(colunas)) != len(colunas)
            or set(colunas) - {"nome", "tipo_localidade"}
        ):
            raise ValidationError("Use o cabeçalho nome ou nome,tipo_localidade.")
        total = 0
        for linha in leitor:
            if not linha or (len(linha) == 1 and not linha[0].strip()):
                continue
            numero = leitor.line_num + 1
            if len(linha) != len(colunas):
                raise ValidationError(
                    f"Linha {numero}: quantidade de campos incorreta."
                )
            dados = dict(zip(colunas, (campo.strip() for campo in linha), strict=True))
            try:
                gravar_parametro(autor=autor, tipo="bairros", dados=dados)
            except ValidationError as erro:
                raise ValidationError(
                    f"Linha {numero}: {' '.join(erro.messages)}"
                ) from erro
            total += 1
        if not total:
            raise ValidationError("O arquivo precisa conter ao menos um bairro.")
        return total


@login_required
@require_http_methods(["GET", "POST"])
def cadastrar(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    lote = request.POST.get("acao") == "importar"
    postagem = request.method == "POST"
    cadastro = Cadastro(request.POST if postagem and not lote else None)
    importacao = Importacao(
        request.POST if lote else None, request.FILES if lote else None
    )
    formulario = importacao if lote else cadastro
    if postagem and formulario.is_valid():
        try:
            if lote:
                total = importar(importacao.cleaned_data["arquivo"], request.user)
                aviso = f"Importação concluída. Bairros cadastrados: {total}."
            else:
                gravar_parametro(
                    autor=request.user, tipo="bairros", dados=cadastro.cleaned_data
                )
                aviso = "Bairro cadastrado."
        except ValidationError as erro:
            formulario.add_error(None, " ".join(erro.messages))
        except (UnicodeDecodeError, csv.Error):
            formulario.add_error(
                None, "Confira a formatação do CSV e use a codificação UTF-8."
            )
        except IntegrityError:
            formulario.add_error(
                None,
                "Não foi possível concluir o cadastro. Verifique se o nome já existe.",
            )
        else:
            request.session["aviso_bairros"] = aviso
            return redirect("listar-bairros")
    return render(
        request,
        "catalogos/cadastro_bairro.html",
        {
            "cadastro": cadastro,
            "importacao": importacao,
        },
    )
