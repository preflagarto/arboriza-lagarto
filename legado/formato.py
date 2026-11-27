"""Convenções do catálogo compartilhadas pelos exportadores Flask e Django."""

import base64
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
FIELDS = (
    "familia",
    "nome_cientifico",
    "nome_comum",
    "origem",
    "ocorrencia",
    "porte",
    "estagio_sucessional",
    "caracteristicas",
    "fenologia",
    "uso",
)
PHOTOS = {"foto_arvore": "Árvore", "foto_fruto": "Fruto", "foto_folha": "Folha"}


def filename_for(tree: dict) -> str:
    return f"arvore-{tree['id']:04d}.html"


LOGO_SEMDU = BASE_DIR / "static" / "semdu_prefeitura.png"
LOGO_BRASAO = BASE_DIR / "static" / "brasao_lagarto.webp"
EQUIPE_TECNICA = [
    ("Arthur Sérgio de Almeida Reis", "Prefeito do Município de Lagarto"),
    (
        "Jackson Santos do Nascimento Junior",
        "Secretário Municipal de Desenvolvimento Urbano",
    ),
    ("Aline Oliveira Moura", "Engenheira Florestal"),
    ("Rafael Dias de Aragão", "Técnico em Agrimensura"),
    ("DEBORAH EVELLEN ALMEIDA REIS", "Estagiária de Biologia"),
    ("Verônica da Costa Reis", "Estagiária de Arquitetura"),
]


def institutional_assets() -> dict:
    return {
        "semdu": "data:image/png;base64,"
        + base64.b64encode(LOGO_SEMDU.read_bytes()).decode("ascii"),
        "brasao": "data:image/webp;base64,"
        + base64.b64encode(LOGO_BRASAO.read_bytes()).decode("ascii"),
    }
