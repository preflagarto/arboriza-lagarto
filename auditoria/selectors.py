from django.db.models import QuerySet

from .models import LogAuditoria


def consultar_logs(**valores) -> QuerySet[LogAuditoria]:
    campos = {
        "usuario": "servidor__usuario__uuid",
        "acao": "tipo_acao",
        "inicio": "criado_em__date__gte",
        "fim": "criado_em__date__lte",
    }
    return (
        LogAuditoria.objects.select_related("servidor__usuario")
        .filter(
            **{
                campo: valores[chave]
                for chave, campo in campos.items()
                if valores.get(chave)
            }
        )
        .order_by("-criado_em", "-pk")
    )
