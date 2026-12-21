from django.db.models import Prefetch, QuerySet

from inventario.selectors import rotulo_condicao

from .models import FichaLegada, FotoLegada


def fichas_catalogo() -> QuerySet[FichaLegada]:
    return (
        FichaLegada.objects.select_related("arvore__especie", "arvore__bairro")
        .annotate(rotulo_estado=rotulo_condicao("arvore__estado_fitossanitario"))
        .order_by("dados__nome_comum", "id_origem")
    )


def fichas_revisao(situacao: str = "") -> QuerySet[FichaLegada]:
    fichas = FichaLegada.objects.select_related(
        "revisor", "especie", "arvore"
    ).prefetch_related(
        Prefetch(
            "fotos",
            queryset=FotoLegada.objects.defer("conteudo", "miniatura").order_by("tipo"),
        )
    )
    if situacao:
        fichas = fichas.filter(situacao=situacao)
    return fichas.order_by("id_origem")
