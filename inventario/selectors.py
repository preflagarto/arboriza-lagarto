from uuid import UUID

from django.db.models import Count, Prefetch, Q, QuerySet

from .models import Arvore, FotoArvore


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
            queryset=FotoArvore.objects.filter(ativa=True).order_by("-principal", "pk"),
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
