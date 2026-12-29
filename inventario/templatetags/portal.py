from django import template
from django.urls import reverse

register = template.Library()

INICIO = {"url": "catalogo-publico", "titulo": "Início"}
GESTAO = {"url": "painel-equipe", "titulo": "Gestão"}

# Cada rota informa o título e, quando existir, a página de nível anterior.
TRILHAS: dict[str, tuple[str, str | None]] = {
    "mapa": ("Mapa arbóreo", None),
    "transparencia": ("Transparência", None),
    "acessibilidade": ("Acessibilidade", None),
    "mapa-do-site": ("Mapa do site", None),
    "privacidade": ("Privacidade", None),
    "legislacao": ("Legislação ambiental", None),
    "arvore-publica": ("Ficha da árvore", None),
    "conta-login": ("Entrar", None),
    "login-revisao": ("Entrar", None),
    "cadastrar-cidadao": ("Cadastrar conta", "conta-login"),
    "recuperar-senha": ("Recuperar senha", "conta-login"),
    "redefinir-senha": ("Criar nova senha", "conta-login"),
    "primeiro-administrador": ("Primeiro administrador", None),
    "minha-conta": ("Minha conta", None),
    "denunciar": ("Registrar denúncia", None),
    "consulta-denuncia": ("Denúncia", "minha-conta"),
    "escrever-comentario": ("Comentário", None),
}
TRILHAS_GESTAO: dict[str, tuple[str, str | None]] = {
    "painel-equipe": ("Visão geral", None),
    "listar-bairros": ("Bairros", None),
    "cadastrar-bairro": ("Cadastro de bairros", "listar-bairros"),
    "listar-arvores": ("Árvores", None),
    "nova-arvore": ("Cadastrar árvore", "listar-arvores"),
    "editar-arvore": ("Editar árvore", "listar-arvores"),
    "nova-intervencao": ("Registrar intervenção", "listar-arvores"),
    "gestao-especies": ("Espécies botânicas", None),
    "editar-especie": ("Editar espécie", "gestao-especies"),
    "pendencias-legado": ("Revisão do catálogo histórico", None),
    "revisao-web": ("Revisar ficha", "pendencias-legado"),
    "fila-equipe": ("Fila de denúncias", None),
    "consulta-denuncia": ("Denúncia", "fila-equipe"),
    "configuracoes-usuarios": ("Usuários", None),
    "configuracoes-novo-usuario": ("Cadastrar usuário", "configuracoes-usuarios"),
    "configuracoes-editar-usuario": ("Editar usuário", "configuracoes-usuarios"),
    "configuracoes-remover-usuario": ("Remover usuário", "configuracoes-usuarios"),
    "configuracoes-condicoes": ("Condições fitossanitárias", None),
    "configuracoes-comentarios": ("Comentários", None),
    "configuracoes-moderar": ("Revisar comentário", "configuracoes-comentarios"),
    "configuracoes-auditoria": ("Histórico de alterações", None),
}


@register.inclusion_tag("portal/trilha.html", takes_context=True)
def trilha(context, gestao: bool = False):
    """Mostra a posição da página atual na estrutura do portal."""
    request = context.get("request")
    rota = getattr(getattr(request, "resolver_match", None), "url_name", None)
    trilhas = TRILHAS_GESTAO if gestao else TRILHAS
    if rota not in trilhas:
        return {"atual": None}
    atual, anterior = trilhas[rota]
    niveis = [GESTAO if gestao else INICIO]
    if anterior:
        niveis.append({"url": anterior, "titulo": trilhas[anterior][0]})
    return {
        "atual": atual,
        "niveis": [
            {"url": reverse(nivel["url"]), "titulo": nivel["titulo"]}
            for nivel in niveis
        ],
    }
