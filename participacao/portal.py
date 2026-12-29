from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from catalogos.models import Bairro, CategoriaDenuncia
from comum.formularios import adicionar_erros
from inventario.forms import AJUDA_LATITUDE, AJUDA_LONGITUDE
from inventario.models import Arvore

from .models import Comentario
from .services import abrir_denuncia, alterar_comentario, comentar


def recusar_comentario(request, arvore, mensagem):
    return render(
        request,
        "portal/operacao_recusada.html",
        {
            "titulo": "O comentário não foi enviado",
            "mensagem": mensagem,
            "voltar": reverse("arvore-publica", args=[arvore.uuid]) + "#comentarios",
            "rotulo_voltar": "Voltar aos comentários",
        },
        status=400,
    )


@login_required
@require_POST
def escrever_comentario(request, uuid):
    arvore = get_object_or_404(Arvore, uuid=uuid)
    if not request.user.cidadao_id:
        raise PermissionDenied
    texto = request.POST.get("texto", "").strip()
    if not texto and not (request.POST.get("comentario") and "excluir" in request.POST):
        return recusar_comentario(request, arvore, "O comentário precisa conter texto.")
    if request.POST.get("comentario"):
        try:
            identificador = forms.UUIDField().clean(request.POST["comentario"])
        except ValidationError as erro:
            raise Http404 from erro
        item = get_object_or_404(
            Comentario,
            arvore=arvore,
            uuid=identificador,
            cidadao=request.user.cidadao,
            excluido_pelo_autor=False,
        )
        excluir = "excluir" in request.POST
        if excluir and "confirmar" not in request.POST:
            return render(
                request,
                "participacao/excluir_comentario.html",
                {"arvore": arvore, "comentario": item},
            )
        alterar_comentario(
            autor=request.user, uuid=item.uuid, texto=None if excluir else texto
        )
        messages.success(
            request, "Comentário excluído." if excluir else "Comentário atualizado."
        )
    else:
        try:
            novo = comentar(autor=request.user, arvore_uuid=arvore.uuid, texto=texto)
        except ValidationError as erro:
            return recusar_comentario(request, arvore, " ".join(erro.messages))
        messages.success(
            request,
            "Comentário enviado. Ele será publicado após a moderação."
            if novo.pendente_moderacao
            else "Comentário publicado.",
        )
    return redirect("arvore-publica", uuid=uuid)


class NovaDenuncia(forms.Form):
    categoria = forms.ModelChoiceField(
        queryset=CategoriaDenuncia.objects.filter(ativo=True).order_by("nome"),
        to_field_name="uuid",
    )
    descricao = forms.CharField(
        label="Descrição",
        help_text="Conte o que aconteceu, quando e como encontrar o local.",
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    bairro = forms.ModelChoiceField(
        queryset=Bairro.objects.filter(ativo=True).order_by("nome"),
        to_field_name="uuid",
        required=False,
    )
    latitude = forms.DecimalField(
        max_digits=9, decimal_places=6, required=False, help_text=AJUDA_LATITUDE
    )
    longitude = forms.DecimalField(
        max_digits=9, decimal_places=6, required=False, help_text=AJUDA_LONGITUDE
    )
    endereco_referencia = forms.CharField(
        label="Endereço de referência (opcional)", max_length=255, required=False
    )


@login_required
@require_http_methods(["GET", "POST"])
def denunciar(request):
    if not request.user.cidadao_id:
        raise PermissionDenied(
            "A denúncia é registrada com uma conta de cidadão. "
            "A equipe municipal acompanha os casos pela fila de denúncias."
        )
    arvore = None
    if request.GET.get("arvore"):
        try:
            arvore = get_object_or_404(
                Arvore, uuid=forms.UUIDField().clean(request.GET["arvore"])
            )
        except ValidationError as erro:
            raise Http404 from erro
    form = NovaDenuncia(request.POST if request.method == "POST" else None)
    for campo in ("bairro", "latitude", "longitude"):
        if arvore:
            del form.fields[campo]
        else:
            form.fields[campo].required = True
    if form.is_valid():
        dados = form.cleaned_data.copy()
        dados["categoria"] = dados["categoria"].uuid
        if dados.get("bairro"):
            dados["bairro"] = dados["bairro"].uuid
        try:
            denuncia = abrir_denuncia(
                autor=request.user,
                arvore=arvore.uuid if arvore else None,
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                **dados,
            )
        except ValidationError as erro:
            adicionar_erros(form, erro)
        else:
            messages.success(
                request,
                f"Denúncia registrada. Seu protocolo é {denuncia.protocolo}. "
                "Avisaremos por e-mail e em Minha conta quando houver novidade.",
            )
            return redirect("consulta-denuncia", uuid=denuncia.uuid)
    return render(request, "portal/denunciar.html", {"form": form, "arvore": arvore})
