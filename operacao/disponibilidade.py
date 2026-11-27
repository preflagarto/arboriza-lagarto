"""Sonda HTTPS de minuto em minuto e relatório mensal em UTC."""

import argparse
import calendar
import sqlite3
import sys
from datetime import UTC, datetime
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

ALVOS = ("catalogo", "ficha")


def disponivel(url: str) -> bool:
    # HEAD verifica a rota pública sem incrementar o contador da árvore.
    try:
        with urlopen(Request(url, method="HEAD"), timeout=10) as resposta:
            return resposta.status == 200 and resposta.url == url
    except (URLError, HTTPException, OSError, ValueError):
        return False


def coletar(db: sqlite3.Connection, origem: str, arvore: str, minuto: int) -> bool:
    urls = (origem.rstrip("/") + "/", origem.rstrip("/") + f"/arvores/{arvore}/")
    resultados = [disponivel(url) for url in urls]
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO amostras VALUES (?, ?, ?)",
            [(minuto, alvo, ok) for alvo, ok in zip(ALVOS, resultados, strict=True)],
        )
    return all(resultados)


def relatorio(db: sqlite3.Connection, mes: str) -> bool:
    inicio = datetime.strptime(mes, "%Y-%m").replace(tzinfo=UTC)
    primeiro = int(inicio.timestamp()) // 60
    minutos = calendar.monthrange(inicio.year, inicio.month)[1] * 1440
    fim = primeiro + minutos
    atingiu = True
    for alvo in ALVOS:
        amostras, sucessos = db.execute(
            "SELECT COUNT(*), COALESCE(SUM(ok), 0) FROM amostras "
            "WHERE minuto >= ? AND minuto < ? AND alvo = ?",
            (primeiro, fim, alvo),
        ).fetchone()
        print(
            f"{mes} {alvo}: {100 * sucessos / minutos:.3f}% disponíveis, "
            f"{amostras - sucessos} falhas, {minutos - amostras} minutos sem amostra."
        )
        atingiu &= sucessos * 1000 >= minutos * 995
    return atingiu


def main() -> bool:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("banco", help="arquivo SQLite persistente do observador")
    comandos = parser.add_subparsers(dest="comando", required=True)
    sonda = comandos.add_parser("coletar")
    sonda.add_argument("origem", help="origem HTTPS pública do portal")
    sonda.add_argument("arvore", type=UUID, help="UUID de uma placa publicada")
    resumo = comandos.add_parser("relatorio")
    resumo.add_argument("mes", help="mês encerrado, no formato AAAA-MM")
    args = parser.parse_args()
    with sqlite3.connect(args.banco) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS amostras "
            "(minuto INTEGER, alvo TEXT, ok INTEGER, PRIMARY KEY (minuto, alvo))"
        )
        if args.comando == "relatorio":
            return relatorio(db, args.mes)
        origem = urlsplit(args.origem)
        if origem.scheme != "https" or not origem.hostname or origem.path.strip("/"):
            parser.error("Informe uma origem HTTPS.")
        return coletar(
            db, args.origem, str(args.arvore), int(datetime.now(UTC).timestamp()) // 60
        )


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
