"""Inventário somente leitura de uma cópia do catálogo Flask."""

import hashlib
import io
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .formato import FIELDS, PHOTOS


@dataclass
class Imagem:
    caminho: str
    formato: str
    conteudo: bytes
    sha256: str
    miniatura: bytes | None


@dataclass
class FichaOrigem:
    dados: dict
    inventario: dict
    fotos: dict[str, Imagem]


def ler_imagem(uploads: Path, caminho: str, capa: bool) -> Imagem:
    # O Flask grava arquivos diretamente em uploads/. Nunca seguir links da cópia.
    arquivo = uploads / caminho
    if (
        Path(caminho).name != caminho
        or "\\" in caminho
        or arquivo.is_symlink()
        or uploads.is_symlink()
    ):
        raise ValueError("caminho inseguro")
    if not arquivo.is_file():
        raise ValueError("arquivo ausente")
    with arquivo.open("rb") as entrada:
        limite = 12 * 1024 * 1024
        conteudo = entrada.read(limite + 1)
    if len(conteudo) > limite:
        raise ValueError("imagem excede o limite de 12 MB do legado")
    miniatura = None
    try:
        with Image.open(io.BytesIO(conteudo)) as imagem:
            formato = (imagem.format or "").lower()
            if (
                formato not in {"webp", "jpeg", "png", "gif"}
                or imagem.width * imagem.height > 25_000_000
            ):
                raise ValueError("formato ou dimensões inválidas")
            imagem.load()
            if capa:
                imagem.thumbnail((500, 360), Image.Resampling.LANCZOS)
                saida = io.BytesIO()
                imagem.convert("RGB").save(saida, "WEBP", quality=68)
                miniatura = saida.getvalue()
    except (OSError, SyntaxError, Image.DecompressionBombError) as erro:
        raise ValueError("imagem inválida") from erro
    return Imagem(
        caminho, formato, conteudo, hashlib.sha256(conteudo).hexdigest(), miniatura
    )


def inventariar(pasta: Path) -> Iterator[FichaOrigem]:
    banco = pasta / "arvores.db"
    if not banco.is_file():
        raise ValueError("A cópia deve conter arvores.db.")
    with closing(
        sqlite3.connect(banco.resolve().as_uri() + "?mode=ro", uri=True)
    ) as origem:
        origem.row_factory = sqlite3.Row
        origem.execute("PRAGMA query_only = ON")
        origem.execute("BEGIN")
        colunas = {r["name"] for r in origem.execute("PRAGMA table_info(arvores)")}
        if "id" not in colunas:
            raise ValueError("A tabela arvores precisa de um identificador id.")
        # Mesmo nome científico sinaliza revisão. Não prova que seja o mesmo exemplar.
        grupos: dict[str, list[int]] = defaultdict(list)
        if "nome_cientifico" in colunas:
            for id_origem, nome in origem.execute(
                "SELECT id, nome_cientifico FROM arvores ORDER BY id"
            ):
                if nome and nome.strip():
                    grupos[nome.strip().casefold()].append(id_origem)
        for linha in origem.execute("SELECT * FROM arvores ORDER BY id"):
            dados = dict(linha)
            if not isinstance(dados["id"], int) or dados["id"] <= 0:
                raise ValueError("Identificador de origem inválido.")
            ausentes = [
                campo
                for campo in (*FIELDS, "slug", "criado_em", "atualizado_em", *PHOTOS)
                if not (dados.get(campo) or "").strip()
            ]
            nome = (dados.get("nome_cientifico") or "").strip().casefold()
            fotos = {}
            problemas = {}
            for tipo in PHOTOS:
                caminho = dados.get(tipo)
                if caminho:
                    try:
                        fotos[tipo] = ler_imagem(
                            pasta / "uploads", caminho, tipo == "foto_arvore"
                        )
                    except (ValueError, OSError) as erro:
                        problemas[tipo] = str(erro)
            yield FichaOrigem(
                dados,
                {
                    "campos_ausentes": ausentes,
                    "a_confirmar_na_revisao": [
                        "exemplar",
                        "especie",
                        "bairro",
                        "endereco_referencia",
                        "latitude",
                        "longitude",
                        "porte_estimado",
                        "estado_fitossanitario",
                        "fotografia",
                    ],
                    "possiveis_duplicatas": [
                        i for i in grupos[nome] if i != dados["id"]
                    ],
                    "problemas_fotos": problemas,
                },
                fotos,
            )
