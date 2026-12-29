from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe

from catalogos.models import Bairro
from comum.formularios import adicionar_erros

from .models import Denuncia, StatusDenuncia
from .selectors import denuncias_visiveis
from .services import PROXIMOS_STATUS, tramitar_denuncia
from .views import FiltrosDenuncias


@login_required
@require_safe
def fila(request):
    if not request.user.is_staff:
        raise PermissionDenied
    filtros = FiltrosDenuncias(request.GET)
    filtros.fields["status"].widget = forms.Select(
        choices=[("", "Todos"), *StatusDenuncia.choices]
    )
    filtros.fields["bairro"].widget = forms.Select(
        choices=[
            ("", "Todos"),
            *Bairro.objects.order_by("nome").values_list("uuid", "nome"),
        ]
    )
    registros = (
        denuncias_visiveis(request.user, **filtros.cleaned_data)
        if filtros.is_valid()
        else Denuncia.objects.none()
    )
    pagina = Paginator(registros, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "portal/fila.html",
        {"filtros": filtros, "pagina": pagina},
        status=400 if filtros.errors else 200,
    )


class Parecer(forms.Form):
    status_novo = forms.ChoiceField(choices=StatusDenuncia.choices, label="Situação")
    parecer_tecnico = forms.CharField(
        label="Parecer técnico", widget=forms.Textarea(attrs={"rows": 5})
    )
    observacoes_vistoria = forms.CharField(
        label="Observações da vistoria",
        required=False,
        widget=forms.Textarea(attrs={"rows": 5}),
    )


@login_required
@require_http_methods(["GET", "POST"])
def consulta_denuncia(request, uuid):
    denuncia = get_object_or_404(denuncias_visiveis(request.user), uuid=uuid)
    form = None
    if request.method == "POST" and not request.user.is_staff:
        raise PermissionDenied
    if request.method == "POST" and denuncia.status not in PROXIMOS_STATUS:
        return render(
            request,
            "portal/operacao_recusada.html",
            {
                "titulo": "Esta denúncia já foi encerrada",
                "mensagem": "Denúncias concluídas ou improcedentes não recebem novos pareceres.",
                "voltar": reverse("consulta-denuncia", args=[uuid]),
                "rotulo_voltar": "Voltar à denúncia",
            },
            status=409,
        )
    if request.user.is_staff and denuncia.status in PROXIMOS_STATUS:
        form = Parecer(
            request.POST if request.method == "POST" else None,
            initial={"status_novo": denuncia.status},
        )
        campo = form.fields["status_novo"]
        assert isinstance(campo, forms.ChoiceField)
        campo.choices = [
            (valor, rotulo)
            for valor, rotulo in StatusDenuncia.choices
            if valor == denuncia.status or valor in PROXIMOS_STATUS[denuncia.status]
        ]
        if form.is_valid():
            try:
                tramitar_denuncia(
                    autor=request.user,
                    denuncia_uuid=uuid,
                    fotos=tuple(request.FILES.getlist("fotos")),
                    descricoes=tuple(request.POST.getlist("descricoes")),
                    **form.cleaned_data,
                )
            except ValidationError as erro:
                adicionar_erros(form, erro)
            else:
                messages.success(
                    request, "Parecer registrado. O cidadão será avisado por e-mail."
                )
                return redirect("consulta-denuncia", uuid=uuid)
    return render(
        request,
        "portal/denuncia.html",
        {
            "denuncia": denuncia,
            "form": form,
            "fotos": denuncia.fotos.defer("conteudo").order_by("pk"),
        },
    )
