from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy

from inventario.portal import arvore_publica

from . import views
from .revisao_web import Pendencias, RevisarNoCampo

urlpatterns = [
    path(
        "revisao/legado/entrar/",
        LoginView.as_view(
            template_name="legado/login.html",
            next_page=reverse_lazy("pendencias-legado"),
        ),
        name="login-revisao",
    ),
    path(
        "revisao/legado/sair/",
        LogoutView.as_view(next_page=reverse_lazy("login-revisao")),
        name="logout-revisao",
    ),
    path("revisao/legado/", Pendencias.as_view(), name="pendencias-legado"),
    path("revisao/legado/<uuid:uuid>/", RevisarNoCampo.as_view(), name="revisao-web"),
    path("api/legado/fichas/", views.FilaRevisao.as_view(), name="fila-revisao"),
    path(
        "api/legado/fichas/<uuid:uuid>/revisar/",
        views.Revisao.as_view(),
        name="revisar-ficha",
    ),
    path("arvores/<uuid:uuid>/", arvore_publica, name="arvore-publica"),
    path("midias/legado/<uuid:uuid>/", views.foto_publica, name="foto-legada"),
    path("arquivos/<str:caminho>", views.foto_publica),
    path("catalogo", views.indice, name="catalogo-legado"),
    path("catalogo/arvore/<int:id_origem>", views.ficha_historica, name="ficha-legada"),
    path("arvores/<int:id_origem>/visualizar", views.ficha_historica),
    path("arvore-<int:id_origem>.html", views.ficha_historica),
    path("index.html", views.indice, {"offline": True}),
    path("arvores/<int:id_origem>/exportar", views.ficha_historica, {"download": True}),
    path("exportar-catalogo", views.indice, {"offline": True, "download": True}),
    path("baixar-todos-html", views.baixar_pacote),
    path("exportar-todas", views.baixar_pacote),
]
