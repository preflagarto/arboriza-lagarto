from django import forms
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_safe

from identidade.permissoes import administrador_requerido
from identidade.selectors import contas_funcionais

from .models import LogAuditoria
from .selectors import consultar_logs
from .views import Filtros


@administrador_requerido
@require_safe
def historico(request):
    filtros = Filtros(request.GET)
    filtros.fields["usuario"].widget = forms.Select(
        choices=[
            ("", "Todos"),
            *contas_funcionais().values_list("uuid", "nome_completo"),
        ]
    )
    filtros.fields["inicio"].widget = forms.DateInput(attrs={"type": "date"})
    filtros.fields["fim"].widget = forms.DateInput(attrs={"type": "date"})
    valido = filtros.is_valid()
    registros = (
        consultar_logs(**filtros.cleaned_data)
        if valido
        else LogAuditoria.objects.none()
    )
    return render(
        request,
        "auditoria/historico.html",
        {
            "filtros": filtros,
            "pagina": Paginator(registros, 50).get_page(request.GET.get("page")),
        },
        status=200 if valido else 400,
    )
