from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import (
    require_http_methods,
    require_safe,
)
from django.views.decorators.vary import vary_on_headers

from catalogos.selectors import opcoes_fitossanitarias
from comum.formularios import adicionar_erros
from legado.formato import FIELDS
from participacao.models import StatusDenuncia
from participacao.selectors import (
    comentarios_publicos,
    configuracao_comentarios,
    denuncias_visiveis,
    resolucao_publica,
)

from .forms import (
    AJUDA_LATITUDE,
    AJUDA_LONGITUDE,
    FiltrosCatalogo,
    filtros_visuais,
)
from .models import Arvore, Intervencao
from .selectors import (
    arvores_publicas,
    historico_arvore,
    legenda_fitossanitaria,
    painel_transparencia,
    pontos_do_mapa,
)
from .services import contar_visita


@require_safe
def mapa(request):
    return render(
        request,
        "portal/mapa.html",
        {"filtros": filtros_visuais(request.GET), "legenda": legenda_fitossanitaria()},
    )


@require_safe
def pontos(request):
    filtro = FiltrosCatalogo(request.GET)
    if not filtro.is_valid():
        return JsonResponse(filtro.errors, status=400)
    arvores = pontos_do_mapa(**filtro.cleaned_data)
    return JsonResponse(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [float(a["longitude"]), float(a["latitude"])],
                    },
                    "properties": {
                        "codigo": a["codigo_identificador"],
                        "especie": a["especie__nome_popular"],
                        "estado": a["estado_fitossanitario"],
                        "cientifico": a["especie__nome_cientifico"],
                        "bairro": a["bairro__nome"],
                        "endereco": a["endereco_referencia"],
                        "rotulo": a["rotulo_estado"],
                        "foto": a["foto"],
                        "url": reverse("arvore-publica", args=[a["uuid"]]),
                    },
                }
                for a in arvores.iterator()
            ],
        }
    )


@require_safe
def arvore_publica(request, uuid):
    arvore = get_object_or_404(
        arvores_publicas().select_related("fichalegada"), uuid=uuid
    )
    if request.method == "GET":
        contar_visita(
            arvore, request.session.session_key or request.META.get("REMOTE_ADDR", "")
        )
    ficha = getattr(arvore, "fichalegada", None)
    botanica = [
        (campo.replace("_", " ").capitalize(), ficha.dados[campo])
        for campo in FIELDS
        if ficha and ficha.dados.get(campo)
    ]
    return render(
        request,
        "inventario/arvore.html",
        {
            "arvore": arvore,
            "botanica": botanica,
            "ficha": ficha,
            "intervencoes": historico_arvore(arvore),
            "comentarios": comentarios_publicos(
                uuid, getattr(request.user, "cidadao_id", None)
            ),
            "politica_comentarios": configuracao_comentarios(),
        },
    )


@vary_on_headers("HX-Target", "HX-History-Restore-Request")
@require_safe
def transparencia(request):
    hoje = timezone.localdate()
    periodos = {
        "ano": hoje.replace(month=1, day=1),
        "90d": hoje - timedelta(days=89),
        "historico": None,
    }
    periodo = request.GET.get("periodo", "historico")
    if periodo not in periodos:
        periodo = "historico"
    inicio = periodos[periodo]
    parcial = (
        request.headers.get("HX-Target") == "painel-transparencia"
        and request.headers.get("HX-History-Restore-Request") != "true"
    )
    return render(
        request,
        "portal/transparencia/painel.html"
        if parcial
        else "portal/transparencia/index.html",
        {
            **painel_transparencia(inicio, hoje),
            "periodo": periodo,
            "hoje": hoje,
            "inicio": inicio,
            "resolucao": resolucao_publica(inicio),
        },
    )


@login_required
@require_safe
def painel(request):
    if not request.user.is_staff:
        raise PermissionDenied
    contexto = Arvore.objects.aggregate(
        total=Count("pk"),
        bairros=Count("bairro", distinct=True),
        especies=Count("especie", distinct=True),
    )
    denuncias = denuncias_visiveis(request.user)
    pendentes = denuncias.exclude(
        status__in=[StatusDenuncia.CONCLUIDA, StatusDenuncia.IMPROCEDENTE]
    )
    contexto["pendencias"] = pendentes[:3]
    contexto["total_pendencias"] = pendentes.count()
    contexto["vistorias"] = denuncias.filter(
        status=StatusDenuncia.VISTORIA_AGENDADA
    ).count()
    contexto["recentes"] = (
        arvores_publicas().prefetch_related(None).order_by("-criado_em", "-pk")[:4]
    )
    return render(request, "portal/gestao.html", contexto)


@login_required
@require_safe
def listar_arvores(request):
    if not request.user.is_staff:
        raise PermissionDenied
    filtros = filtros_visuais(request.GET)
    filtros.fields["busca"].label = "Código, espécie ou endereço"
    filtros.fields["estado"].label = "Estado fitossanitário"
    arvores = Arvore.objects.none()
    if filtros.is_valid():
        arvores = arvores_publicas(**filtros.cleaned_data).prefetch_related(None)
    pagina = Paginator(arvores, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "portal/listar_arvores.html",
        {"filtros": filtros, "pagina": pagina},
        status=400 if filtros.errors else 200,
    )


class EscolhaEspecie(forms.ModelChoiceField):
    def label_from_instance(self, especie):
        return f"{especie.nome_popular} — {especie.nome_cientifico}"


class DadosArvore(forms.ModelForm):
    estado_fitossanitario = forms.ChoiceField(
        label="Estado fitossanitário",
        choices=lambda: [("", "Selecione"), *opcoes_fitossanitarias()],
    )

    class Meta:
        model = Arvore
        field_classes = {"especie": EscolhaEspecie}
        labels = {
            "especie": "Espécie",
            "porte_estimado": "Porte estimado",
            "endereco_referencia": "Endereço de referência",
            "observacoes": "Observações",
        }
        widgets = {
            "observacoes": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "endereco_referencia": "Rua, praça ou ponto conhecido próximo à árvore.",
            "latitude": AJUDA_LATITUDE,
            "longitude": AJUDA_LONGITUDE,
            "observacoes": "Texto exibido no catálogo público da árvore.",
        }
        fields = (
            "especie",
            "bairro",
            "porte_estimado",
            "estado_fitossanitario",
            "endereco_referencia",
            "latitude",
            "longitude",
            "observacoes",
        )


@login_required
@require_http_methods(["GET", "POST"])
def editar_arvore(request, uuid=None):
    from django.db import IntegrityError

    from .services import gravar_arvore

    if not request.user.is_staff:
        raise PermissionDenied
    arvore = get_object_or_404(Arvore, uuid=uuid) if uuid else None
    form = DadosArvore(
        request.POST if request.method == "POST" else None, instance=arvore
    )
    for campo in ("especie", "bairro"):
        campo_catalogo = form.fields[campo]
        if (
            isinstance(campo_catalogo, forms.ModelChoiceField)
            and campo_catalogo.queryset is not None
        ):
            campo_catalogo.queryset = campo_catalogo.queryset.filter(ativo=True)
    fotos = arvore.fotos.defer("conteudo").filter(ativa=True) if arvore else []
    if form.is_valid():
        dados = form.cleaned_data.copy()
        for campo in ("especie", "bairro"):
            dados[campo] = dados[campo].uuid
        try:
            exemplar = gravar_arvore(
                autor=request.user,
                uuid=uuid,
                dados=dados,
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                textos_fotos={
                    foto.uuid: request.POST[f"descricao-{foto.uuid}"]
                    for foto in fotos
                    if f"descricao-{foto.uuid}" in request.POST
                },
                substituir=forms.UUIDField(required=False).clean(
                    request.POST.get("substituir_foto")
                ),
            )
        except ValidationError as erro:
            adicionar_erros(form, erro)
        except IntegrityError:
            form.add_error(None, "Já existe uma árvore nessas coordenadas.")
        else:
            messages.success(
                request,
                f"Alterações salvas na árvore {exemplar.codigo_identificador}."
                if uuid
                else f"Árvore cadastrada com o código {exemplar.codigo_identificador}.",
            )
            return redirect("arvore-publica", uuid=exemplar.uuid)
    return render(
        request,
        "portal/editar_arvore.html",
        {"form": form, "arvore": arvore, "fotos": fotos},
    )


class DadosIntervencao(forms.ModelForm):
    estado_resultante = forms.ChoiceField(
        label="Estado resultante",
        choices=lambda: [("", "Selecione"), *opcoes_fitossanitarias()],
    )

    class Meta:
        model = Intervencao
        fields = (
            "tipo_acao",
            "data_intervencao",
            "estado_resultante",
            "parecer_tecnico",
        )
        labels = {
            "tipo_acao": "Tipo de ação",
            "data_intervencao": "Data da intervenção",
            "parecer_tecnico": "Parecer técnico",
        }
        widgets = {
            "data_intervencao": forms.DateInput(
                attrs={"type": "date"}, format="%Y-%m-%d"
            )
        }


@login_required
@require_http_methods(["GET", "POST"])
def intervencao(request, uuid):
    from .services import registrar_intervencao

    if not request.user.is_staff:
        raise PermissionDenied
    arvore = get_object_or_404(Arvore, uuid=uuid)
    form = DadosIntervencao(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            registrar_intervencao(
                autor=request.user,
                arvore_uuid=uuid,
                fotos=tuple(request.FILES.getlist("fotos")),
                descricoes=tuple(request.POST.getlist("descricoes")),
                **form.cleaned_data,
            )
        except ValidationError as erro:
            adicionar_erros(form, erro)
        else:
            messages.success(request, "Intervenção registrada no histórico da árvore.")
            return redirect("arvore-publica", uuid=uuid)
    return render(request, "portal/intervencao.html", {"arvore": arvore, "form": form})
