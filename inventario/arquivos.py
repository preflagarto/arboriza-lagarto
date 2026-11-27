from io import BytesIO

import qrcode
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_safe
from qrcode.image.svg import SvgPathImage

from .models import Arvore, FotoArvore, FotoIntervencao


@require_safe
def qr_arvore(request, uuid, formato):
    arvore = get_object_or_404(
        Arvore.objects.only("uuid", "codigo_identificador"), uuid=uuid
    )
    url = settings.PUBLIC_BASE_URL.rstrip("/") + reverse("arvore-publica", args=[uuid])
    codigo = qrcode.QRCode(box_size=32, border=4)
    codigo.add_data(url)
    saida = BytesIO()
    if formato == "svg":
        codigo.make_image(image_factory=SvgPathImage).save(saida)
    else:
        codigo.make_image().save(saida, format="PNG")
    resposta = HttpResponse(
        saida.getvalue(),
        content_type="image/svg+xml" if formato == "svg" else "image/png",
    )
    resposta["Content-Disposition"] = (
        f'inline; filename="{arvore.codigo_identificador}.{formato}"'
    )
    return resposta


@require_safe
def foto_arvore(request, uuid):
    foto = get_object_or_404(FotoArvore, uuid=uuid, ativa=True, conteudo__isnull=False)
    assert foto.conteudo is not None
    return HttpResponse(bytes(foto.conteudo), content_type="image/webp")


@require_safe
def foto_intervencao(request, uuid):
    foto = get_object_or_404(FotoIntervencao, uuid=uuid, conteudo__isnull=False)
    assert foto.conteudo is not None
    return HttpResponse(bytes(foto.conteudo), content_type="image/webp")
