from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from django.db.models import Count, OuterRef, Prefetch, Q, QuerySet, Subquery

from catalogos.selectors import condicoes_fitossanitarias, opcoes_fitossanitarias

from .models import Arvore, Estado, FotoArvore, FotoIntervencao, Intervencao

SIMBOLOS_FITOSSANITARIOS: dict[str, str] = {
    Estado.SAUDAVEL: "✓",
    Estado.EM_TRATAMENTO: "+",
    Estado.RISCO_DE_QUEDA: "!",
    Estado.SUPRIMIDA: "×",
}


@dataclass(frozen=True)
class CondicaoDaLegenda:
    valor: str
    nome: str
    simbolo: str


def legenda_fitossanitaria() -> list[CondicaoDaLegenda]:
    """Dá a cada condição um símbolo próprio, para que a cor não seja o único sinal."""
    legenda = []
    adicionais = 0
    for valor, nome in opcoes_fitossanitarias():
        simbolo = SIMBOLOS_FITOSSANITARIOS.get(valor)
        if simbolo is None:
            adicionais += 1
            simbolo = str(adicionais)
        legenda.append(CondicaoDaLegenda(valor, nome, simbolo))
    return legenda


def rotulo_condicao(campo: str) -> Subquery:
    return Subquery(
        condicoes_fitossanitarias().filter(codigo=OuterRef(campo)).values("nome")[:1]
    )


def arvores_publicas(
    *,
    busca: str = "",
    bairro: UUID | None = None,
    especie: UUID | None = None,
    estado: str = "",
    nativas: bool = False,
) -> QuerySet[Arvore]:
    arvores = (
        Arvore.objects.select_related("especie", "bairro")
        .annotate(rotulo_estado=rotulo_condicao("estado_fitossanitario"))
        .prefetch_related(
            Prefetch(
                "fotos",
                queryset=FotoArvore.objects.defer("conteudo")
                .filter(ativa=True)
                .order_by("-principal", "pk"),
                to_attr="fotos_publicas",
            )
        )
    )
    if nativas:
        arvores = arvores.filter(especie__nativa=True)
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
            "rotulo_estado",
            "especie__nome_cientifico",
            "bairro__nome",
            "endereco_referencia",
            "foto",
        )
    )


def historico_arvore(arvore: Arvore) -> QuerySet[Intervencao]:
    return (
        Intervencao.objects.filter(arvore=arvore)
        .annotate(
            rotulo_estado_anterior=rotulo_condicao("estado_anterior"),
            rotulo_estado_resultante=rotulo_condicao("estado_resultante"),
        )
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
        em_pe=Count("pk", filter=~Q(estado_fitossanitario=Estado.SUPRIMIDA)),
        nativas=Count("pk", filter=Q(especie__nativa=True)),
        especies_com_nativa=Count("pk", filter=Q(especie__nativa__isnull=False)),
        total_especies=Count("especie_id", distinct=True),
        total_bairros=Count("bairro_id", distinct=True),
    )
    com_foto = (
        FotoArvore.objects.filter(ativa=True).values("arvore_id").distinct().count()
    )
    em_pe = totais.pop("em_pe")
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
        "percentual_saudaveis": round(100 * totais["saudaveis"] / em_pe, 1)
        if em_pe
        else 0,
        "percentual_nativas": round(100 * totais["nativas"] / base_nativas, 1)
        if base_nativas
        else 0,
        "bairros": bairros,
        "especies_destaque": especies_destaque,
    }


def painel_transparencia(inicio: date | None, hoje: date) -> dict:
    arvores = Arvore.objects.all()
    acoes = Intervencao.objects.filter(data_intervencao__lte=hoje)
    if inicio:
        arvores = arvores.filter(criado_em__date__gte=inicio)
        acoes = acoes.filter(data_intervencao__gte=inicio)

    contagens = {
        linha["estado_fitossanitario"]: linha["total"]
        for linha in arvores.values("estado_fitossanitario").annotate(total=Count("pk"))
    }
    total = sum(contagens.values())
    # A árvore suprimida continua no inventário, mas não tem saúde a avaliar.
    em_pe = total - contagens.get(Estado.SUPRIMIDA, 0)
    origens = {
        "nativas": Count("pk", filter=Q(especie__nativa=True)),
        "classificadas": Count("pk", filter=Q(especie__nativa__isnull=False)),
    }
    bairros = list(
        arvores.values("bairro__nome")
        .annotate(total=Count("pk"), **origens)
        .order_by("-total", "bairro__nome")
    )
    estados = []
    acumulado = 0
    for condicao in legenda_fitossanitaria():
        quantidade = contagens.get(condicao.valor, 0)
        avaliada = condicao.valor != Estado.SUPRIMIDA
        percentual = 100 * quantidade / em_pe if em_pe and avaliada else 0
        estados.append(
            dict(
                valor=condicao.valor,
                nome=condicao.nome,
                simbolo=condicao.simbolo,
                total=quantidade,
                percentual=percentual,
                # O intervalo separa os segmentos vizinhos do gráfico.
                traco=percentual if percentual == 100 else max(percentual - 1, 0.5),
                deslocamento=-acumulado,
            )
        )
        acumulado += percentual

    return {
        "total": total,
        "em_pe": em_pe,
        "bairros": bairros,
        "estados": estados,
        "saudaveis": contagens.get(Estado.SAUDAVEL, 0),
        "nativas": sum(b["nativas"] for b in bairros),
        "classificadas": sum(b["classificadas"] for b in bairros),
        "total_especies": arvores.values("especie_id").distinct().count(),
        "especies": arvores.values("especie__nome_popular", "especie__nome_cientifico")
        .annotate(total=Count("pk"))
        .order_by("-total", "especie__nome_cientifico")[:10],
        "acoes": acoes.select_related("arvore__bairro")
        .annotate(rotulo_estado_resultante=rotulo_condicao("estado_resultante"))
        .defer("parecer_tecnico")
        .order_by("-data_intervencao", "-pk")[:10],
    }
