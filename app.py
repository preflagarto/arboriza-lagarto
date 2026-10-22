"""Arboriza Lagarto: cadastro local e gerador de páginas independentes por árvore."""
from __future__ import annotations

import base64
import io
import os
import re
import secrets
import sqlite3
import unicodedata
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, send_file,
    send_from_directory, session, url_for,
)
from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 25_000_000
from werkzeug.exceptions import RequestEntityTooLarge

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = Path(os.environ.get("ARBORIZA_DATA_DIR", BASE_DIR / "instance"))
UPLOAD_DIR = INSTANCE_DIR / "uploads"
DB_PATH = INSTANCE_DIR / "arvores.db"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SECRET_FILE = INSTANCE_DIR / ".secret-key"
if not SECRET_FILE.exists():
    SECRET_FILE.write_text(secrets.token_hex(32), encoding="utf-8")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("ARBORIZA_SECRET_KEY", SECRET_FILE.read_text(encoding="utf-8")),
    MAX_CONTENT_LENGTH=36 * 1024 * 1024,
    TEMPLATES_AUTO_RELOAD=True,
)

FIELDS = (
    "familia", "nome_cientifico", "nome_comum", "origem", "ocorrencia",
    "porte", "estagio_sucessional", "caracteristicas", "fenologia", "uso",
)
PHOTOS = {"foto_arvore": "Árvore", "foto_fruto": "Fruto", "foto_folha": "Folha"}
MAX_IMAGE_BYTES = 12 * 1024 * 1024


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        get_db().execute("""
            CREATE TABLE IF NOT EXISTS arvores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT NOT NULL DEFAULT '',
                familia TEXT NOT NULL DEFAULT '',
                nome_cientifico TEXT NOT NULL DEFAULT '',
                nome_comum TEXT NOT NULL DEFAULT '',
                origem TEXT NOT NULL DEFAULT '',
                ocorrencia TEXT NOT NULL DEFAULT '',
                porte TEXT NOT NULL DEFAULT '',
                estagio_sucessional TEXT NOT NULL DEFAULT '',
                caracteristicas TEXT NOT NULL DEFAULT '',
                fenologia TEXT NOT NULL DEFAULT '',
                uso TEXT NOT NULL DEFAULT '',
                foto_arvore TEXT,
                foto_fruto TEXT,
                foto_folha TEXT,
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            )
        """)
        get_db().commit()


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", ascii_text))[:65] or "arvore"


def filename_for(tree: dict) -> str:
    return f"arvore-{tree['id']:04d}.html"


def get_tree(tree_id: int) -> dict:
    row = get_db().execute("SELECT * FROM arvores WHERE id = ?", (tree_id,)).fetchone()
    if row is None:
        abort(404)
    return dict(row)


def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


def check_csrf():
    if not secrets.compare_digest(session.get("csrf_token", ""), request.form.get("csrf_token", "")):
        abort(400, "Token de segurança inválido. Atualize a página e tente novamente.")


def save_photo(upload) -> str | None:
    """Validate a real image and normalize/compress to self-contained WebP."""
    if not upload or not upload.filename:
        return None
    data = upload.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Cada imagem deve ter no máximo 12 MB.")
    if not data:
        raise ValueError("A imagem enviada está vazia.")
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP", "GIF"}:
                raise ValueError("Use fotos nos formatos JPG, PNG, WebP ou GIF.")
            source.seek(0)  # GIF animado: somente o primeiro quadro
            picture = ImageOps.exif_transpose(source)
            picture.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            if picture.mode not in ("RGB", "RGBA"):
                picture = picture.convert("RGBA" if "transparency" in picture.info else "RGB")
            if picture.mode == "RGBA":
                bg = Image.new("RGBA", picture.size, (255, 255, 255, 255))
                picture = Image.alpha_composite(bg, picture).convert("RGB")
            name = f"{uuid.uuid4().hex}.webp"
            picture.save(UPLOAD_DIR / name, "WEBP", quality=81, method=5)
            return name
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError("A foto não pôde ser lida. Escolha uma imagem JPG, PNG ou WebP válida.") from exc


def delete_photo(filename: str | None):
    if filename and re.fullmatch(r"[a-f0-9]{32}\.webp", filename):
        (UPLOAD_DIR / filename).unlink(missing_ok=True)


def form_values() -> dict:
    return {field: request.form.get(field, "").strip() for field in FIELDS}


def validate_form(values: dict):
    errors = []
    if not values["nome_comum"]:
        errors.append("Informe o nome comum da árvore.")
    if not values["nome_cientifico"]:
        errors.append("Informe o nome científico da árvore.")
    for field, value in values.items():
        if len(value) > 12000:
            errors.append(f"O campo {field.replace('_', ' ')} ultrapassa o limite de caracteres.")
    return errors


def write_photos(original: dict | None):
    photos = {key: (original or {}).get(key) for key in PHOTOS}
    added, removed = [], []
    try:
        for key in PHOTOS:
            upload = request.files.get(key)
            if upload and upload.filename:
                filename = save_photo(upload)
                added.append(filename)
                if photos[key]:
                    removed.append(photos[key])
                photos[key] = filename
            elif request.form.get("remover_" + key) == "1":
                if photos[key]:
                    removed.append(photos[key])
                photos[key] = None
        return photos, added, removed
    except ValueError:
        for filename in added:
            delete_photo(filename)
        raise


def write_tree(values: dict, photos: dict, tree: dict | None):
    db = get_db()
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    slug = slugify(values["nome_comum"])
    names = list(FIELDS) + list(PHOTOS)
    data = [values[field] for field in FIELDS] + [photos[key] for key in PHOTOS]
    if tree:
        sql = f"UPDATE arvores SET {', '.join(name + ' = ?' for name in names)}, slug = ?, atualizado_em = ? WHERE id = ?"
        db.execute(sql, [*data, slug, now, tree["id"]])
        tree_id = tree["id"]
    else:
        columns = ", ".join([*names, "slug", "criado_em", "atualizado_em"])
        placeholders = ", ".join("?" for _ in range(len(names) + 3))
        cur = db.execute(f"INSERT INTO arvores ({columns}) VALUES ({placeholders})", [*data, slug, now, now])
        tree_id = cur.lastrowid
    db.commit()
    return tree_id


def image_data_uri(filename: str | None) -> str | None:
    if not filename or not re.fullmatch(r"[a-f0-9]{32}\.webp", filename):
        return None
    path = UPLOAD_DIR / filename
    if not path.is_file():
        return None
    return "data:image/webp;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


# Identidade visual e créditos institucionais usados em TODAS as páginas públicas.
LOGO_SEMDU = BASE_DIR / "static" / "semdu_prefeitura.png"
LOGO_BRASAO = BASE_DIR / "static" / "brasao_lagarto.webp"
EQUIPE_TECNICA = [
    ("Arthur Sérgio de Almeida Reis", "Prefeito do Município de Lagarto"),
    ("Jackson Santos do Nascimento Junior", "Secretário Municipal de Desenvolvimento Urbano"),
    ("Aline Oliveira Moura", "Engenheira Florestal"),
    ("Rafael Dias de Aragão", "Técnico em Agrimensura"),
    ("DEBORAH EVELLEN ALMEIDA REIS", "Estagiária de Biologia"),
    ("Verônica da Costa Reis", "Estagiária de Arquitetura"),
]


def institutional_assets() -> dict:
    return {
        "semdu": "data:image/png;base64," + base64.b64encode(LOGO_SEMDU.read_bytes()).decode("ascii"),
        "brasao": "data:image/webp;base64," + base64.b64encode(LOGO_BRASAO.read_bytes()).decode("ascii"),
    }


def catalog_thumbnail(filename: str | None) -> str | None:
    """Thumbnails compactos, incorporados ao catálogo HTML independente."""
    if not filename or not re.fullmatch(r"[a-f0-9]{32}\.webp", filename):
        return None
    path = UPLOAD_DIR / filename
    if not path.is_file():
        return None
    try:
        with Image.open(path) as source:
            picture = source.convert("RGB")
            picture.thumbnail((500, 360), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            picture.save(output, "WEBP", quality=68, method=4)
            return "data:image/webp;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        return None


def render_static_page(tree: dict, catalog_href: str = "index.html") -> str:
    images = {key: image_data_uri(tree.get(key)) for key in PHOTOS}
    return render_template("public.html", tree=tree, images=images, logos=institutional_assets(),
                           team=EQUIPE_TECNICA, catalog_href=catalog_href)


@app.context_processor
def global_context():
    return {"project_name": "Arboriza Lagarto"}


@app.errorhandler(RequestEntityTooLarge)
def too_large(error):
    flash("Os arquivos enviados excedem 36 MB no total. Reduza o tamanho das fotos.", "error")
    return redirect(request.referrer or url_for("new_tree")), 303


@app.route("/")
def home():
    query = request.args.get("busca", "").strip()
    if query:
        items = get_db().execute("""
            SELECT * FROM arvores WHERE nome_comum LIKE ? OR nome_cientifico LIKE ? OR familia LIKE ?
            ORDER BY atualizado_em DESC, id DESC
        """, tuple([f"%{query}%"] * 3)).fetchall()
    else:
        items = get_db().execute("SELECT * FROM arvores ORDER BY atualizado_em DESC, id DESC").fetchall()
    count = get_db().execute("SELECT COUNT(*) FROM arvores").fetchone()[0]
    with_photos = get_db().execute("SELECT COUNT(*) FROM arvores WHERE foto_arvore IS NOT NULL").fetchone()[0]
    return render_template("home.html", trees=[dict(x) for x in items], count=count,
                           with_photos=with_photos, query=query)


@app.route("/arvores/nova", methods=["GET", "POST"])
def new_tree():
    if request.method == "POST":
        check_csrf()
        values = form_values()
        errors = validate_form(values)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("form.html", tree=values, is_edit=False), 422
        try:
            photos, added, removed = write_photos(None)
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("form.html", tree=values, is_edit=False), 422
        try:
            tree_id = write_tree(values, photos, None)
        except Exception:
            for filename in added:
                delete_photo(filename)
            raise
        flash("Árvore cadastrada! Você já pode visualizar ou exportar a página.", "success")
        return redirect(url_for("edit_tree", tree_id=tree_id))
    return render_template("form.html", tree={}, is_edit=False)


@app.route("/arvores/<int:tree_id>/editar", methods=["GET", "POST"])
def edit_tree(tree_id):
    tree = get_tree(tree_id)
    if request.method == "POST":
        check_csrf()
        values = form_values()
        errors = validate_form(values)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("form.html", tree={**tree, **values}, is_edit=True), 422
        try:
            photos, added, removed = write_photos(tree)
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("form.html", tree={**tree, **values}, is_edit=True), 422
        try:
            write_tree(values, photos, tree)
        except Exception:
            for filename in added:
                delete_photo(filename)
            raise
        for filename in removed:
            delete_photo(filename)
        flash("Alterações salvas com sucesso.", "success")
        return redirect(url_for("edit_tree", tree_id=tree_id))
    return render_template("form.html", tree=tree, is_edit=True)


@app.route("/arvores/<int:tree_id>/excluir", methods=["POST"])
def delete_tree(tree_id):
    check_csrf()
    tree = get_tree(tree_id)
    get_db().execute("DELETE FROM arvores WHERE id = ?", (tree_id,))
    get_db().commit()
    for key in PHOTOS:
        delete_photo(tree.get(key))
    flash(f"Cadastro de {tree['nome_comum']} excluído.", "success")
    return redirect(url_for("home"))


@app.route("/arquivos/<filename>")
def uploaded_photo(filename):
    if not re.fullmatch(r"[a-f0-9]{32}\.webp", filename):
        abort(404)
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/catalogo")
def public_catalog():
    """Catálogo público em tempo real, sem ações de edição."""
    trees = [dict(t) for t in get_db().execute("SELECT * FROM arvores ORDER BY nome_comum COLLATE NOCASE, id")]
    thumbs = {tree["id"]: url_for("uploaded_photo", filename=tree["foto_arvore"])
              for tree in trees if tree["foto_arvore"]}
    return render_template("catalog.html", trees=trees, logos=institutional_assets(),
                           team=EQUIPE_TECNICA, thumbnails=thumbs,
                           tree_link=lambda tree: url_for("public_tree", tree_id=tree["id"]))


@app.route("/catalogo/arvore/<int:tree_id>")
def public_tree(tree_id):
    """Ficha botânica pública, atualizada automaticamente após cada edição."""
    html = render_static_page(get_tree(tree_id), catalog_href=url_for("public_catalog"))
    return app.response_class(html, mimetype="text/html")


@app.route("/arvores/<int:tree_id>/visualizar")
def preview_tree(tree_id):
    html = render_static_page(get_tree(tree_id), catalog_href=url_for("public_catalog"))
    return app.response_class(html, mimetype="text/html")


@app.route("/arvores/<int:tree_id>/exportar")
def export_tree(tree_id):
    tree = get_tree(tree_id)
    data = render_static_page(tree).encode("utf-8")
    return send_file(io.BytesIO(data), as_attachment=True, download_name=filename_for(tree),
                     mimetype="text/html")


def build_index(trees: list[dict]) -> str:
    thumbs = {tree["id"]: catalog_thumbnail(tree.get("foto_arvore")) for tree in trees}
    return render_template("catalog.html", trees=trees, logos=institutional_assets(),
                           team=EQUIPE_TECNICA, thumbnails=thumbs, tree_link=filename_for)


@app.route("/exportar-catalogo")
def export_catalog():
    """Baixa index.html autônomo, sem dependências externas."""
    trees = [dict(t) for t in get_db().execute(
        "SELECT * FROM arvores ORDER BY nome_comum COLLATE NOCASE, id"
    )]
    result = build_index(trees).encode("utf-8")
    return send_file(io.BytesIO(result), as_attachment=True,
                     download_name="index.html", mimetype="text/html")


@app.route("/baixar-todos-html")
@app.route("/exportar-todas")
def export_all():
    trees = [dict(t) for t in get_db().execute("SELECT * FROM arvores ORDER BY nome_comum, id")]
    if not trees:
        flash("Cadastre uma árvore antes de exportar.", "error")
        return redirect(url_for("home"))
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for tree in trees:
            archive.writestr(filename_for(tree), render_static_page(tree).encode("utf-8"))
        archive.writestr("index.html", build_index(trees).encode("utf-8"))
    output.seek(0)
    return send_file(output, as_attachment=True, download_name="arvores-lagarto-site.zip",
                     mimetype="application/zip")


init_db()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Gerador local de páginas de árvores")
    parser.add_argument("--porta", type=int, default=5000)
    parser.add_argument("--host", default="0.0.0.0", help="Interface de rede (padrão: 0.0.0.0)")
    args = parser.parse_args()
    print(f"\n🌿 Arboriza Lagarto (neste PC): http://127.0.0.1:{args.porta}")
    print(f"🌐 Outros dispositivos: http://SEU-IPV4:{args.porta}")
    print("⚠️ Sem login: use apenas em rede Wi-Fi confiável; não abra a porta à internet.\n")
    app.run(host=args.host, port=args.porta, debug=False)
