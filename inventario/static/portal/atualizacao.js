"use strict";
// Informa carregamento, resultado e falha das trocas de conteúdo feitas pelo HTMX.
(() => {
    const aviso = document.getElementById("aviso-atualizacao");
    let focoDaPaginacao = false;

    function informar(texto, falha = false) {
        aviso.textContent = texto;
        aviso.classList.toggle("aviso-atualizacao--falha", falha);
        aviso.classList.toggle("sr-only", !falha);
    }

    document.body.addEventListener("htmx:beforeRequest", ({detail}) => {
        focoDaPaginacao = Boolean(detail.elt.closest(".pagination"));
        detail.target.setAttribute("aria-busy", "true");
        informar("Carregando…");
    });
    document.body.addEventListener("htmx:afterSettle", () => {
        const atualizado = document.querySelector("[data-titulo-pagina]");
        if (!atualizado) return;
        document.title = atualizado.dataset.tituloPagina;
        informar(atualizado.dataset.resumo);
        if (focoDaPaginacao) document.getElementById("titulo-resultados")?.focus();
        focoDaPaginacao = false;
    });
    for (const evento of ["htmx:responseError", "htmx:sendError", "htmx:timeout"]) {
        document.body.addEventListener(evento, ({detail}) => {
            detail.target?.removeAttribute("aria-busy");
            informar("Não foi possível atualizar a página. Verifique sua conexão e tente novamente.", true);
        });
    }
})();
