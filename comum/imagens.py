from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, ImageOps, UnidentifiedImageError


def webp(arquivo: UploadedFile) -> bytes:
    if arquivo.size is None or arquivo.size > 5 * 1024 * 1024:
        raise ValidationError("Cada foto deve ter até 5 MB.")
    try:
        arquivo.seek(0)
        with Image.open(arquivo) as original:
            if (
                original.format not in ("JPEG", "PNG", "WEBP")
                or original.width * original.height > 25_000_000
            ):
                raise ValidationError(
                    "Envie uma foto JPEG, PNG ou WebP de até 25 megapixels."
                )
            imagem = ImageOps.exif_transpose(original).convert("RGB")
            imagem.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            saida = BytesIO()
            imagem.save(saida, "WEBP", quality=82)
            return saida.getvalue()
    except (
        OSError,
        UnidentifiedImageError,
        Image.DecompressionBombError,
        ValueError,
    ) as erro:
        raise ValidationError("A fotografia não pôde ser lida.") from erro
