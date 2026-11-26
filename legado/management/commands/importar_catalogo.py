import json
import sqlite3
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError, CommandParser

from legado.formato import PHOTOS
from legado.models import FichaLegada
from legado.origem import inventariar
from legado.services import importar_ficha


class Command(BaseCommand):
    help = "Inventaria uma cópia de arvores.db e uploads/ e importa as fichas para revisão."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "pasta", type=Path, help="Pasta da cópia do catálogo Flask."
        )
        parser.add_argument(
            "--simular",
            "--dry-run",
            action="store_true",
            help="Inventariar sem escrever no destino.",
        )

    def handle(self, *args, **options):
        contagem: Counter[str] = Counter()
        vistos = set()
        try:
            for origem in inventariar(options["pasta"]):
                resultado = "simulada" if options["simular"] else importar_ficha(origem)
                contagem[resultado] += 1
                vistos.add(origem.dados["id"])
                self.stdout.write(
                    json.dumps(
                        {
                            "id_origem": origem.dados["id"],
                            "resultado": resultado,
                            "caminhos": {
                                tipo: origem.dados.get(tipo) for tipo in PHOTOS
                            },
                            **origem.inventario,
                        },
                        ensure_ascii=False,
                    )
                )
        except (sqlite3.Error, OSError, ValueError) as erro:
            raise CommandError(str(erro)) from erro
        total = {"total_origem": len(vistos), "resultados": dict(contagem)}
        if not options["simular"]:
            total["ids_ausentes_na_copia"] = sorted(
                set(FichaLegada.objects.values_list("id_origem", flat=True)) - vistos
            )
        self.stdout.write(json.dumps(total, ensure_ascii=False))
