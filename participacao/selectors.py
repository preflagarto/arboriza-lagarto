from datetime import date
from uuid import UUID

from django.contrib.auth.models import AnonymousUser
from django.db.models import Count, QuerySet

from identidade.models import Usuario

from .models import Comentario, Denuncia, FotoDenuncia


def denuncias_visiveis(
    autor: Usuario | AnonymousUser,
    *,
    status: str = "",
    bairro: UUID | None = None,
    data_abertura: date | None = None,
    arvore: UUID | None = None,
) -> QuerySet[Denuncia]:
    fila = Denuncia.objects.select_related("categoria", "bairro", "arvore")
    if not autor.is_authenticated or not autor.is_active:
        return fila.none()
    if not autor.is_staff:
        if autor.cidadao_id is None:
            return fila.none()
        fila = fila.filter(cidadao_id=autor.cidadao_id)
    if status:
        fila = fila.filter(status=status)
    if bairro:
        fila = fila.filter(bairro__uuid=bairro)
    if data_abertura:
        fila = fila.filter(criado_em__date=data_abertura)
    if arvore:
        fila = fila.filter(arvore__uuid=arvore)
    return fila.order_by("-criado_em", "pk")


def anexos_visiveis(
    autor: Usuario | AnonymousUser, denuncia_uuid: UUID
) -> QuerySet[FotoDenuncia]:
    return FotoDenuncia.objects.filter(
        denuncia__in=denuncias_visiveis(autor).filter(uuid=denuncia_uuid)
    )


def indicadores_denuncias(autor: Usuario) -> list[dict]:
    return list(
        denuncias_visiveis(autor)
        .values("status")
        .annotate(total=Count("pk"))
        .order_by("status")
    )


def comentarios_publicos(arvore_uuid: UUID) -> QuerySet[Comentario]:
    return (
        Comentario.objects.select_related("cidadao__usuario")
        .only("uuid", "texto", "criado_em", "cidadao__usuario__nome_completo")
        .filter(arvore__uuid=arvore_uuid, oculto=False, excluido_pelo_autor=False)
        .order_by("-criado_em", "-pk")
    )


def resolucao_publica(inicio: date | None = None) -> dict:
    from django.db.models import Q

    from .models import StatusDenuncia

    denuncias = Denuncia.objects.all()
    if inicio:
        denuncias = denuncias.filter(criado_em__date__gte=inicio)
    dados = denuncias.aggregate(
        total=Count("pk"),
        concluidas=Count("pk", filter=Q(status=StatusDenuncia.CONCLUIDA)),
    )
    return {
        **dados,
        "percentual": round(100 * dados["concluidas"] / dados["total"], 1)
        if dados["total"]
        else 0,
    }
