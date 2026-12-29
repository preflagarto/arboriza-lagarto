from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import ValidationError
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, TemplateView

from catalogos.models import Bairro, Especie
from catalogos.selectors import opcoes_fitossanitarias
from inventario.models import Porte

from .models import Situacao
from .selectors import fichas_revisao
from .services import revisar_ficha
from .views import EntradaRevisao

ROTULOS = {
    "situacao": "Esta ficha descreve",
    "especie": "Espécie confirmada",
    "bairro": "Bairro",
    "endereco_referencia": "Endereço de referência",
    "latitude": "Latitude",
    "longitude": "Longitude",
    "porte_estimado": "Porte",
    "estado_fitossanitario": "Estado fitossanitário",
    "foto_confirmada": "Fotografia principal",
    "foto_sha256": "Fotografia principal",
}
# A tela reúne os dois dados da foto em um único grupo.
CAMPOS_DA_TELA = {"foto_sha256": "foto_confirmada"}


class AcessoRevisao(LoginRequiredMixin, UserPassesTestMixin):
    request: HttpRequest
    login_url = reverse_lazy("login-revisao")

    def test_func(self):
        return self.request.user.is_active and self.request.user.is_staff


class Pendencias(AcessoRevisao, ListView):
    template_name = "legado/pendencias.html"
    context_object_name = "fichas"
    paginate_by = 30

    def get_queryset(self):
        return fichas_revisao(Situacao.PENDENTE)


class RevisarNoCampo(AcessoRevisao, TemplateView):
    template_name = "legado/revisao.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "ficha": get_object_or_404(fichas_revisao(), uuid=self.kwargs["uuid"]),
            "especies": Especie.objects.filter(ativo=True).order_by(
                "nome_popular", "nome_cientifico"
            ),
            "bairros": Bairro.objects.filter(ativo=True).order_by("nome"),
            "portes": Porte.choices,
            "estados": opcoes_fitossanitarias(),
            "dados": self.request.POST,
        }

    def post(self, request, uuid):
        contexto = self.get_context_data()
        # O valor selecionado identifica a versão da imagem que o servidor viu.
        tipo, _, digest = request.POST.get("fotografia", "").partition(":")
        campos = {nome: valor for nome, valor in request.POST.items() if valor}
        campos.update({"foto_confirmada": tipo, "foto_sha256": digest} if tipo else {})
        entrada = EntradaRevisao(data=campos)
        if entrada.is_valid():
            try:
                ficha = revisar_ficha(
                    ficha_uuid=uuid, autor=request.user, **entrada.validated_data
                )
            except ValidationError as erro:
                contexto["erros"] = [{"texto": texto} for texto in erro.messages]
            else:
                if ficha.arvore:
                    return redirect("arvore-publica", uuid=ficha.arvore.uuid)
                return redirect("pendencias-legado")
        else:
            contexto["erros"] = [
                {
                    "campo": CAMPOS_DA_TELA.get(campo, campo)
                    if campo in ROTULOS
                    else None,
                    "rotulo": ROTULOS.get(campo, ""),
                    "texto": texto,
                }
                for campo, textos in entrada.errors.items()
                for texto in textos
            ]
        return self.render_to_response(contexto, status=400)
