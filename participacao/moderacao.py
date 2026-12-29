from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from identidade.permissoes import administrador_requerido

from .models import Comentario, ConfiguracaoComentarios
from .selectors import configuracao_comentarios, fila_moderacao
from .services import configurar_comentarios, moderar_comentario


class PoliticaComentarios(forms.ModelForm):
    class Meta:
        model = ConfiguracaoComentarios
        fields = ("publicacao_ativa", "moderacao_previa")
        labels = {
            "publicacao_ativa": "Aceitar novos comentários",
            "moderacao_previa": "Exigir aprovação antes da publicação",
        }


class FiltrosModeracao(forms.Form):
    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=[
            ("", "Todos"),
            ("pendentes", "Aguardando aprovação"),
            ("publicados", "Publicados"),
            ("ocultos", "Ocultos"),
        ],
    )


class DecisaoModeracao(forms.Form):
    acao = forms.ChoiceField(
        label="Ação",
        choices=[("aprovar", "Aprovar publicação"), ("ocultar", "Ocultar comentário")],
    )
    motivo = forms.CharField(
        label="Motivo da ocultação",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    versao = forms.DateTimeField(widget=forms.HiddenInput)

    def clean(self):
        dados = super().clean() or {}
        if dados.get("acao") == "ocultar" and not dados.get("motivo"):
            self.add_error("motivo", "Informe o motivo da ocultação.")
        return dados


@administrador_requerido
@require_http_methods(["GET", "POST"])
def comentarios(request):
    politica = configuracao_comentarios()
    form = PoliticaComentarios(
        request.POST if request.method == "POST" else None, instance=politica
    )
    if form.is_valid():
        configurar_comentarios(autor=request.user, **form.cleaned_data)
        messages.success(request, "Política de comentários atualizada.")
        return redirect("configuracoes-comentarios")
    filtros = FiltrosModeracao(request.GET)
    itens = fila_moderacao(
        situacao=filtros.cleaned_data["situacao"] if filtros.is_valid() else ""
    )
    return render(
        request,
        "participacao/comentarios.html",
        {
            "form": form,
            "filtros": filtros,
            "pagina": Paginator(itens, 50).get_page(request.GET.get("page")),
        },
    )


@administrador_requerido
@require_http_methods(["GET", "POST"])
def moderar(request, uuid):
    item = get_object_or_404(fila_moderacao(), uuid=uuid)
    form = DecisaoModeracao(
        request.POST if request.method == "POST" else None,
        initial={"versao": item.atualizado_em.isoformat()},
    )
    if not item.pendente_moderacao:
        form.fields["acao"].widget = forms.HiddenInput()
        form.initial["acao"] = "ocultar"
    if form.is_valid():
        dados = form.cleaned_data
        try:
            moderar_comentario(
                autor=request.user,
                uuid=uuid,
                versao=dados["versao"],
                motivo=dados["motivo"] if dados["acao"] == "ocultar" else None,
            )
        except Comentario.DoesNotExist as erro:
            raise Http404 from erro
        except ValidationError as erro:
            form.add_error(None, " ".join(erro.messages))
        else:
            messages.success(
                request,
                "Comentário ocultado."
                if dados["acao"] == "ocultar"
                else "Comentário publicado.",
            )
            return redirect("configuracoes-comentarios")
    return render(
        request, "participacao/moderar.html", {"form": form, "comentario": item}
    )
