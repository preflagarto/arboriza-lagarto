import csv
from collections.abc import Iterable, Sequence

from django.core.exceptions import ValidationError as ErroDominio
from django.db import IntegrityError
from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import exception_handler


def tratar_erro(exc, context):
    if (
        isinstance(exc, IntegrityError)
        and getattr(exc.__cause__, "sqlstate", None) == "23505"
    ):
        return Response(
            {"detail": "Já existe um registro com os dados informados."}, status=409
        )
    if isinstance(exc, ErroDominio):
        exc = ValidationError(getattr(exc, "message_dict", None) or exc.messages)
    return exception_handler(exc, context)


class Paginacao(PageNumberPagination):
    page_size = 50


def exportar_csv(
    nome: str, cabecalho: Sequence[str], linhas: Iterable[Sequence[str]]
) -> HttpResponse:
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta.headers["Content-Disposition"] = f'attachment; filename="{nome}"'
    resposta.headers["Cache-Control"] = "private, no-store"
    escritor = csv.writer(resposta)
    escritor.writerow(cabecalho)
    for linha in linhas:
        escritor.writerow(
            [
                "'" + valor
                if valor.lstrip().startswith(("=", "+", "-", "@"))
                or valor.startswith(("\t", "\r", "\n"))
                else valor
                for valor in linha
            ]
        )
    return resposta


def exportar_relatorio(
    formato: str, nome: str, cabecalho: Sequence[str], linhas: Iterable[Sequence[str]]
) -> HttpResponse:
    if formato == "csv":
        return exportar_csv(f"{nome}.csv", cabecalho, linhas)
    if formato != "pdf":
        raise ValidationError({"formato": "Escolha csv ou pdf."})
    from xml.sax.saxutils import escape

    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate

    resposta = HttpResponse(
        content_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nome}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
    estilos = getSampleStyleSheet()
    tabela: list[list] = [list(cabecalho)]
    for linha in linhas:
        tabela.append(
            [Paragraph(escape(str(valor)), estilos["BodyText"]) for valor in linha]
        )
    titulo = {"arvores": "Inventário de árvores", "denuncias": "Denúncias"}[nome]
    documento = SimpleDocTemplate(resposta, title=titulo)
    documento.build(
        [
            Paragraph(titulo, estilos["Heading1"]),
            LongTable(
                tabela,
                repeatRows=1,
                colWidths=[documento.width / len(cabecalho)] * len(cabecalho),
            ),
        ]
    )
    return resposta
