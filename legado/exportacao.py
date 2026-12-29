import base64
import tempfile
from collections.abc import Iterable
from zipfile import ZIP_DEFLATED, ZipFile

from django.db.models import Prefetch
from django.template.loader import render_to_string
from django.urls import reverse

from .formato import EQUIPE_TECNICA, filename_for, institutional_assets
from .models import FichaLegada, FotoLegada
from .selectors import fichas_catalogo


def imagem_incorporada(conteudo: bytes, formato: str) -> str:
    return f"data:image/{formato};base64," + base64.b64encode(conteudo).decode("ascii")


def html_ficha(
    ficha: FichaLegada, fotos: Iterable[FotoLegada], *, offline: bool, logos: dict
) -> str:
    imagens = {
        foto.tipo: imagem_incorporada(foto.conteudo, foto.formato)
        if offline
        else reverse("foto-legada", args=[foto.uuid])
        for foto in fotos
    }
    return render_to_string(
        "public.html",
        {
            "tree": ficha.dados,
            "images": imagens,
            "logos": logos,
            "team": EQUIPE_TECNICA,
            "legada": True,
            "municipal": ficha.arvore,
            "rotulo_estado": getattr(ficha, "rotulo_estado", None),
            "vlibras": not offline,
            "catalog_href": "index.html" if offline else reverse("catalogo-legado"),
        },
        using="legado",
    )


def catalogo(*, offline: bool, arquivo: ZipFile | None = None) -> str:
    """O índice e as fichas do ZIP são montados a partir dos mesmos registros."""
    logos = institutional_assets()
    registros = []
    miniaturas = {}
    fotos = FotoLegada.objects.order_by("tipo")
    if arquivo is None:
        fotos = fotos.filter(tipo="foto_arvore").defer("conteudo")
    fichas = fichas_catalogo().prefetch_related(
        Prefetch("fotos", queryset=fotos, to_attr="imagens")
    )
    for ficha in fichas.iterator(chunk_size=8):
        registros.append(
            {
                k: ficha.dados.get(k)
                for k in ("id", "nome_comum", "nome_cientifico", "familia")
            }
        )
        for foto in ficha.imagens:
            if foto.tipo == "foto_arvore" and foto.miniatura:
                miniaturas[ficha.id_origem] = (
                    imagem_incorporada(foto.miniatura, "webp")
                    if offline
                    else reverse("foto-legada", args=[foto.uuid])
                )
        if arquivo is not None:
            arquivo.writestr(
                filename_for(ficha.dados),
                html_ficha(ficha, ficha.imagens, offline=True, logos=logos),
            )
    return render_to_string(
        "catalog.html",
        {
            "trees": registros,
            "logos": logos,
            "team": EQUIPE_TECNICA,
            "thumbnails": miniaturas,
            "vlibras": not offline,
            "tree_link": filename_for
            if offline
            else lambda linha: reverse("ficha-legada", args=[linha["id"]]),
        },
        using="legado",
    )


def pacote_offline() -> tempfile.SpooledTemporaryFile[bytes]:
    saida = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
    try:
        with ZipFile(saida, "w", compression=ZIP_DEFLATED, compresslevel=6) as arquivo:
            arquivo.writestr("index.html", catalogo(offline=True, arquivo=arquivo))
        saida.seek(0)
        return saida
    except BaseException:
        saida.close()
        raise
