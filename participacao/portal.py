from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from catalogos.models import Bairro, CategoriaDenuncia
from inventario.models import Arvore

from .models import Comentario
from .services import abrir_denuncia, alterar_comentario, comentar


@login_required
@require_POST
def escrever_comentario(request, uuid):
    arvore = get_object_or_404(Arvore, uuid=uuid)
    if not request.user.cidadao_id:
        raise PermissionDenied
    texto = request.POST.get("texto", "").strip()
    if not texto and not (request.POST.get("comentario") and "excluir" in request.POST):
        return HttpResponseBadRequest("O comentário precisa conter texto.")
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
        alterar_comentario(
            autor=request.user,
            uuid=item.uuid,
            texto=None if "excluir" in request.POST else texto,
        )
    else:
        try:
            comentar(autor=request.user, arvore_uuid=arvore.uuid, texto=texto)
        except ValidationError as erro:
            return HttpResponseBadRequest(" ".join(erro.messages))
    return redirect("arvore-publica", uuid=uuid)


class NovaDenuncia(forms.Form):
    categoria = forms.ModelChoiceField(
        queryset=CategoriaDenuncia.objects.filter(ativo=True).order_by("nome"),
        to_field_name="uuid",
    )
    descricao = forms.CharField(label="Descrição", widget=forms.Textarea)
    bairro = forms.ModelChoiceField(
        queryset=Bairro.objects.filter(ativo=True).order_by("nome"),
        to_field_name="uuid",
        required=False,
    )
    latitude = forms.DecimalField(max_digits=9, decimal_places=6, required=False)
    longitude = forms.DecimalField(max_digits=9, decimal_places=6, required=False)
    endereco_referencia = forms.CharField(
        label="Endereço de referência", max_length=255, required=False
    )


@login_required
@require_http_methods(["GET", "POST"])
def denunciar(request):
    if not request.user.cidadao_id:
        raise PermissionDenied
    arvore = None
    if request.GET.get("arvore"):
        try:
            arvore = get_object_or_404(
                Arvore, uuid=forms.UUIDField().clean(request.GET["arvore"])
            )
        except ValidationError as erro:
            raise Http404 from erro
    form = NovaDenuncia(request.POST if request.method == "POST" else None)
    if arvore:
        for campo in ("bairro", "latitude", "longitude"):
            del form.fields[campo]
    if form.is_valid():
        dados = form.cleaned_data.copy()
        dados["categoria"] = dados["categoria"].uuid
        if dados.get("bairro"):
            dados["bairro"] = dados["bairro"].uuid
        try:
            abrir_denuncia(
                autor=request.user,
                arvore=arvore.uuid if arvore else None,
                fotos=tuple(request.FILES.getlist("fotos")),
                **dados,
            )
        except ValidationError as erro:
            form.add_error(None, " ".join(erro.messages))
        else:
            return redirect("minha-conta")
    return render(request, "portal/denunciar.html", {"form": form, "arvore": arvore})
