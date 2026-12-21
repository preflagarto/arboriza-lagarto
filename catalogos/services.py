from typing import Literal, overload
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import models, transaction

from auditoria.models import AcaoAuditoria
from auditoria.services import registrar_acao
from identidade.models import Usuario
from identidade.permissoes import servidor_responsavel

from .models import Bairro, CategoriaDenuncia, CondicaoFitossanitaria, Especie

CATALOGOS: dict[str, type[Bairro] | type[Especie] | type[CategoriaDenuncia]] = {
    "bairros": Bairro,
    "especies": Especie,
    "categorias": CategoriaDenuncia,
}


@overload
def gravar_parametro(
    *, autor: Usuario, tipo: Literal["especies"], dados: dict, uuid: UUID | None = None
) -> Especie: ...


@overload
def gravar_parametro(
    *, autor: Usuario, tipo: str, dados: dict, uuid: UUID | None = None
) -> models.Model: ...


@transaction.atomic
def gravar_parametro(
    *, autor: Usuario, tipo: str, dados: dict, uuid: UUID | None = None
) -> models.Model:
    servidor = servidor_responsavel(autor, administrador=True)
    modelo = CATALOGOS[tipo]
    item = modelo.objects.select_for_update().get(uuid=uuid) if uuid else modelo()
    antes = {campo: getattr(item, campo) for campo in dados} if uuid else None
    for campo, valor in dados.items():
        if campo not in {
            f.name for f in modelo._meta.fields if f.editable and not f.primary_key
        }:
            raise ValidationError("Campo de catálogo inválido.")
        setattr(item, campo, valor)
    item.full_clean()
    item.save()
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.GESTAO_PARAMETRO,
        entidade=modelo.__name__.upper(),
        registro=str(item.uuid),
        antes=antes,
        depois=dados,
    )
    return item


@transaction.atomic
def adicionar_condicao(
    *, autor: Usuario, codigo: str, nome: str
) -> CondicaoFitossanitaria:
    servidor = servidor_responsavel(autor, administrador=True)
    condicao = CondicaoFitossanitaria(codigo=codigo.strip(), nome=nome.strip())
    condicao.full_clean()
    condicao.save()
    registrar_acao(
        servidor=servidor,
        acao=AcaoAuditoria.GESTAO_PARAMETRO,
        entidade="CONDICAO_FITOSSANITARIA",
        registro=str(condicao.uuid),
        antes=None,
        depois={"codigo": condicao.codigo, "nome": condicao.nome},
    )
    return condicao
