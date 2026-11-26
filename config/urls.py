from django.urls import path

from inventario.views import ArvoresPublicas, CatalogoPublico

urlpatterns = [
    path("", CatalogoPublico.as_view(), name="catalogo-publico"),
    path("api/arvores/", ArvoresPublicas.as_view({"get": "list"}), name="arvore-lista"),
    path(
        "api/arvores/<uuid:uuid>/",
        ArvoresPublicas.as_view({"get": "retrieve"}),
        name="arvore-detalhe",
    ),
]
