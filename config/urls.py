from django.urls import include, path

from identidade.views import CadastroServidor
from inventario.views import (
    ArvoresPublicas,
    CatalogoPublico,
    ExportacaoArvores,
    Indicadores,
    Intervencoes,
)
from participacao.views import (
    AnexoDenuncia,
    DetalheDenuncia,
    ExportacaoDenuncias,
    FilaDenuncias,
    Tramitacoes,
)

urlpatterns = [
    path("", include("config.portal_urls")),
    path("", include("legado.urls")),
    path("api/servidores/", CadastroServidor.as_view(), name="cadastrar-servidor"),
    path("", CatalogoPublico.as_view(), name="catalogo-publico"),
    path(
        "api/arvores/",
        ArvoresPublicas.as_view({"get": "list", "post": "create"}),
        name="arvore-lista",
    ),
    path(
        "api/arvores/<uuid:uuid>/",
        ArvoresPublicas.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="arvore-detalhe",
    ),
    path("api/arvores/exportar/", ExportacaoArvores.as_view(), name="exportar-arvores"),
    path(
        "api/arvores/<uuid:uuid>/intervencoes/",
        Intervencoes.as_view(),
        name="registrar-intervencao",
    ),
    path("api/indicadores/", Indicadores.as_view(), name="indicadores"),
    path("api/denuncias/", FilaDenuncias.as_view(), name="fila-denuncias"),
    path(
        "api/denuncias/exportar/",
        ExportacaoDenuncias.as_view(),
        name="exportar-denuncias",
    ),
    path(
        "api/denuncias/<uuid:uuid>/", DetalheDenuncia.as_view(), name="detalhe-denuncia"
    ),
    path(
        "api/denuncias/<uuid:uuid>/anexos/<uuid:anexo_uuid>/",
        AnexoDenuncia.as_view(),
        name="anexo-denuncia",
    ),
    path(
        "api/denuncias/<uuid:uuid>/tramitacoes/",
        Tramitacoes.as_view(),
        name="tramitar-denuncia",
    ),
]
