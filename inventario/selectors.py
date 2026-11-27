from uuid import UUID

from django.db.models import Count, OuterRef, Prefetch, Q, QuerySet, Subquery

from .models import Arvore, FotoArvore, FotoIntervencao, Intervencao


def arvores_publicas(
    *,
    busca: str = "",
    bairro: UUID | None = None,
    especie: UUID | None = None,
    estado: str = "",
) -> QuerySet[Arvore]:
    arvores = Arvore.objects.select_related("especie", "bairro").prefetch_related(
        Prefetch(
            "fotos",
            queryset=FotoArvore.objects.defer("conteudo")
            .filter(ativa=True)
            .order_by("-principal", "pk"),
            to_attr="fotos_publicas",
        )
    )
    if busca:
        arvores = arvores.filter(
            Q(codigo_identificador__icontains=busca)
            | Q(especie__nome_popular__icontains=busca)
            | Q(especie__nome_cientifico__icontains=busca)
            | Q(endereco_referencia__icontains=busca)
        )
    if bairro:
        arvores = arvores.filter(bairro__uuid=bairro)
    if especie:
        arvores = arvores.filter(especie__uuid=especie)
    if estado:
        arvores = arvores.filter(estado_fitossanitario=estado)
    return arvores.order_by("codigo_identificador")


def indicadores_arvores() -> dict:
    return {
        "total": Arvore.objects.count(),
        "mais_acessadas": list(
            Arvore.objects.order_by("-contador_acessos", "codigo_identificador").values(
                "uuid", "codigo_identificador", "contador_acessos"
            )[:10]
        ),
        "por_estado": list(
            Arvore.objects.values("estado_fitossanitario")
            .annotate(total=Count("pk"))
            .order_by("estado_fitossanitario")
        ),
        "por_bairro": list(
            Arvore.objects.values("bairro__nome")
            .annotate(total=Count("pk"))
            .order_by("bairro__nome")
        ),
    }


def especies_predominantes() -> list[dict]:
    return list(
        Arvore.objects.values("especie__nome_popular", "especie__nome_cientifico")
        .annotate(total=Count("pk"))
        .order_by("-total", "especie__nome_cientifico")[:10]
    )


def pontos_do_mapa(**filtros) -> QuerySet:
    fotos = FotoArvore.objects.filter(arvore_id=OuterRef("pk"), ativa=True).order_by(
        "-principal", "pk"
    )
    return (
        arvores_publicas(**filtros)
        .prefetch_related(None)
        .annotate(foto=Subquery(fotos.values("url_arquivo")[:1]))
        .values(
            "uuid",
            "latitude",
            "longitude",
            "codigo_identificador",
            "especie__nome_popular",
            "estado_fitossanitario",
            "foto",
        )
    )


def historico_arvore(arvore: Arvore) -> QuerySet[Intervencao]:
    return (
        Intervencao.objects.filter(arvore=arvore)
        .order_by("-data_intervencao", "-pk")
        .prefetch_related(
            Prefetch("fotos", queryset=FotoIntervencao.objects.defer("conteudo"))
        )
    )
