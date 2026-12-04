from collections.abc import Iterable
from typing import Any
from uuid import UUID

from django.db.models import Count, OuterRef, Prefetch, Q, QuerySet, Subquery
from django.urls import reverse

from .models import Arvore, Estado, FotoArvore, FotoIntervencao, Intervencao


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


def resumo_portal() -> dict[str, Any]:
    """Agrega indicadores públicos de cobertura e saúde para a página inicial."""
    totais = Arvore.objects.aggregate(
        total=Count("pk"),
        saudaveis=Count("pk", filter=Q(estado_fitossanitario=Estado.SAUDAVEL)),
        nativas=Count("pk", filter=Q(especie__nativa=True)),
        especies_com_nativa=Count("pk", filter=Q(especie__nativa__isnull=False)),
        total_especies=Count("especie_id", distinct=True),
        total_bairros=Count("bairro_id", distinct=True),
    )
    com_foto = (
        FotoArvore.objects.filter(ativa=True).values("arvore_id").distinct().count()
    )
    total = totais["total"]
    base_nativas = totais["especies_com_nativa"]
    bairros_raw = list(
        Arvore.objects.values("bairro__uuid", "bairro__nome")
        .annotate(total=Count("pk"))
        .order_by("-total", "bairro__nome")[:5]
    )
    max_bairro = bairros_raw[0]["total"] if bairros_raw else 0
    bairros = [
        {
            "uuid": item["bairro__uuid"],
            "nome": item["bairro__nome"],
            "total": item["total"],
            "percentual": round(100 * item["total"] / max_bairro) if max_bairro else 0,
        }
        for item in bairros_raw
    ]
    especies_destaque = list(
        Arvore.objects.values(
            "especie__uuid",
            "especie__nome_popular",
            "especie__nome_cientifico",
            "especie__nativa",
            "especie__familia_botanica",
        )
        .annotate(total=Count("pk"))
        .order_by("-total", "especie__nome_cientifico")[:4]
    )
    return {
        **totais,
        "com_foto": com_foto,
        "percentual_saudaveis": round(100 * totais["saudaveis"] / total, 1)
        if total
        else 0,
        "percentual_nativas": round(100 * totais["nativas"] / base_nativas, 1)
        if base_nativas
        else 0,
        "bairros": bairros,
        "especies_destaque": especies_destaque,
    }


def _normalizar_eixo(
    valor: float, minimo: float, maximo: float, indice: int, total: int, eixo: str
) -> float:
    if maximo > minimo:
        return round(14.0 + ((valor - minimo) / (maximo - minimo)) * 72.0, 2)
    if total <= 1:
        return 50.0
    colunas = min(4, total)
    if eixo == "x":
        return round(20.0 + (indice % colunas) * (60.0 / max(colunas - 1, 1)), 2)
    linhas = (total + colunas - 1) // colunas
    return round(24.0 + (indice // colunas) * (52.0 / max(linhas - 1, 1)), 2)


def destaques_mapa(arvores: Iterable[Arvore], limite: int = 50) -> list[dict[str, Any]]:
    """Prepara marcadores normalizados para o inspetor interativo da página inicial."""
    amostra = list(arvores)[:limite]
    if not amostra:
        return []
    lats = [float(a.latitude) for a in amostra]
    lons = [float(a.longitude) for a in amostra]
    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)
    total = len(amostra)
    pontos: list[dict[str, Any]] = []
    for indice, arvore in enumerate(amostra):
        origem = (
            "Nativa"
            if arvore.especie.nativa is True
            else ("Exótica" if arvore.especie.nativa is False else "Não informada")
        )
        x = _normalizar_eixo(
            float(arvore.longitude), min_lon, max_lon, indice, total, "x"
        )
        # Latitude maior fica mais ao norte (menor top % no SVG).
        y = (
            round(
                86.0
                - ((float(arvore.latitude) - min_lat) / (max_lat - min_lat)) * 72.0,
                2,
            )
            if max_lat > min_lat
            else _normalizar_eixo(
                float(arvore.latitude), min_lat, max_lat, indice, total, "y"
            )
        )
        pontos.append(
            {
                "uuid": str(arvore.uuid),
                "codigo": arvore.codigo_identificador,
                "nome": arvore.especie.nome_popular,
                "cientifico": arvore.especie.nome_cientifico,
                "familia": arvore.especie.familia_botanica or "Não informada",
                "origem": origem,
                "porte": arvore.get_porte_estimado_display(),
                "estado": arvore.estado_fitossanitario,
                "rotulo": arvore.get_estado_fitossanitario_display(),
                "bairro": arvore.bairro.nome,
                "endereco": arvore.endereco_referencia,
                "coords": f"{arvore.latitude}, {arvore.longitude}",
                "notas": (
                    arvore.observacoes
                    or arvore.especie.descricao_botanica
                    or "Exemplar georreferenciado no inventário urbano da SEMDU."
                ),
                "url": reverse("arvore-publica", args=[arvore.uuid]),
                "x": x,
                "y": y,
            }
        )
    return pontos
