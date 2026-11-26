import csv
from collections.abc import Iterable, Sequence

from django.core.exceptions import ValidationError as ErroDominio
from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import exception_handler


def tratar_erro(exc, context):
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
