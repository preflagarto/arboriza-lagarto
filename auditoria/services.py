from django.db import transaction

from identidade.models import Servidor

from .models import AcaoAuditoria, LogAuditoria


def registrar_acao(
    *,
    servidor: Servidor,
    acao: AcaoAuditoria,
    entidade: str,
    registro: str,
    antes: dict | None,
    depois: dict,
    using: str = "default",
) -> None:
    # O chamador define a transação de negócio, inclusive para aliases alternativos.
    if not transaction.get_connection(using).in_atomic_block:
        raise RuntimeError("O registro de auditoria exige a transação da operação.")
    LogAuditoria.objects.using(using).create(
        servidor=servidor,
        tipo_acao=acao,
        entidade_afetada=entidade,
        id_registro_afetado=registro,
        dados_anteriores=antes,
        dados_novos=depois,
    )
