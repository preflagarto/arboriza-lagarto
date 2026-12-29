from django.contrib.auth.views import LogoutView
from django.urls import path, register_converter
from django.views.generic import TemplateView

from auditoria.gestao import historico
from auditoria.views import Auditoria
from catalogos import bairros, especies
from catalogos.condicoes import condicoes
from catalogos.views import EditarParametro, Parametros
from identidade import conta, gestao
from identidade.primeiro_admin import primeiro_administrador
from identidade.views import ServidorAdministrado
from inventario import arquivos, portal
from participacao import moderacao
from participacao.painel import consulta_denuncia, fila
from participacao.portal import denunciar, escrever_comentario
from participacao.views import ComentariosArvore, FilaModeracao, MeuComentario, Moderar

urlpatterns = [
    path(
        "acessibilidade/",
        TemplateView.as_view(template_name="portal/acessibilidade.html"),
        name="acessibilidade",
    ),
    path(
        "mapa-do-site/",
        TemplateView.as_view(template_name="portal/mapa_do_site.html"),
        name="mapa-do-site",
    ),
    path(
        "privacidade/",
        TemplateView.as_view(template_name="portal/privacidade.html"),
        name="privacidade",
    ),
    path(
        "legislacao/",
        TemplateView.as_view(template_name="portal/legislacao.html"),
        name="legislacao",
    ),
    path(
        "instalacao/administrador/",
        primeiro_administrador,
        name="primeiro-administrador",
    ),
    path(
        "gestao/arvores/<uuid:uuid>/intervencoes/",
        portal.intervencao,
        name="nova-intervencao",
    ),
    path("gestao/denuncias/", fila, name="fila-equipe"),
    path("gestao/arvores/", portal.listar_arvores, name="listar-arvores"),
    path("gestao/arvores/especies/", especies.gerir, name="gestao-especies"),
    path(
        "gestao/arvores/especies/<uuid:uuid>/editar/",
        especies.gerir,
        name="editar-especie",
    ),
    path("gestao/arvores/nova/", portal.editar_arvore, name="nova-arvore"),
    path("gestao/arvores/<uuid:uuid>/", portal.editar_arvore, name="editar-arvore"),
    path(
        "conta/denuncias/<uuid:uuid>/",
        consulta_denuncia,
        name="consulta-denuncia",
    ),
    path(
        "conta/entrar/",
        conta.Entrar.as_view(),
        name="conta-login",
    ),
    path("conta/sair/", LogoutView.as_view(), name="conta-logout"),
    path("conta/cadastrar/", conta.cadastrar, name="cadastrar-cidadao"),
    path("conta/", conta.perfil, name="minha-conta"),
    path("conta/recuperar/", conta.recuperar, name="recuperar-senha"),
    path("conta/redefinir/<slug:token>/", conta.recuperar, name="redefinir-senha"),
    path("mapa/", portal.mapa, name="mapa"),
    path("api/mapa/", portal.pontos, name="pontos-mapa"),
    path("midias/arvores/<uuid:uuid>/", arquivos.foto_arvore, name="foto-arvore"),
    path(
        "midias/intervencoes/<uuid:uuid>/",
        arquivos.foto_intervencao,
        name="foto-intervencao",
    ),
    path("gestao/bairros/", bairros.listar, name="listar-bairros"),
    path("gestao/bairros/cadastrar/", bairros.cadastrar, name="cadastrar-bairro"),
    path("gestao/", portal.painel, name="painel-equipe"),
    path("gestao/configuracoes/", gestao.usuarios, name="configuracoes-usuarios"),
    path(
        "gestao/configuracoes/usuarios/novo/",
        gestao.usuario,
        name="configuracoes-novo-usuario",
    ),
    path(
        "gestao/configuracoes/usuarios/<uuid:uuid>/",
        gestao.usuario,
        name="configuracoes-editar-usuario",
    ),
    path(
        "gestao/configuracoes/usuarios/<uuid:uuid>/remover/",
        gestao.remover,
        name="configuracoes-remover-usuario",
    ),
    path("gestao/configuracoes/condicoes/", condicoes, name="configuracoes-condicoes"),
    path(
        "gestao/configuracoes/comentarios/",
        moderacao.comentarios,
        name="configuracoes-comentarios",
    ),
    path(
        "gestao/configuracoes/comentarios/<uuid:uuid>/",
        moderacao.moderar,
        name="configuracoes-moderar",
    ),
    path("gestao/configuracoes/auditoria/", historico, name="configuracoes-auditoria"),
    path("transparencia/", portal.transparencia, name="transparencia"),
    path("denuncias/nova/", denunciar, name="denunciar"),
    path(
        "arvores/<uuid:uuid>/comentar/",
        escrever_comentario,
        name="escrever-comentario",
    ),
    path(
        "api/arvores/<uuid:uuid>/comentarios/",
        ComentariosArvore.as_view(),
        name="comentarios-arvore",
    ),
    path(
        "api/comentarios/<uuid:uuid>/", MeuComentario.as_view(), name="meu-comentario"
    ),
    path("api/moderacao/", FilaModeracao.as_view(), name="fila-moderacao"),
    path("api/moderacao/<uuid:uuid>/", Moderar.as_view(), name="moderar"),
    path("api/auditoria/", Auditoria.as_view(), name="auditoria"),
    path(
        "api/servidores/<uuid:uuid>/",
        ServidorAdministrado.as_view(),
        name="editar-servidor",
    ),
]


class FormatoQR:
    regex = "svg|png"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(FormatoQR, "formato_qr")
urlpatterns.append(
    path(
        "arvores/<uuid:uuid>/qr.<formato_qr:formato>",
        arquivos.qr_arvore,
        name="qr-arvore",
    )
)
for tipo in Parametros.tipos:
    urlpatterns += [
        path(
            f"api/parametros/{tipo}/",
            Parametros.as_view(),
            {"tipo": tipo},
            name=f"parametros-{tipo}",
        ),
        path(
            f"api/parametros/{tipo}/<uuid:uuid>/",
            EditarParametro.as_view(),
            {"tipo": tipo},
            name=f"editar-{tipo}",
        ),
    ]
