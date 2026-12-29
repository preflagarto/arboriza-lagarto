"use strict";
(() => {
    const chave = "arboriza-contraste";
    const pagina = document.documentElement;

    function lerPreferencia() {
        // O navegador pode bloquear o armazenamento. Nesse caso, a escolha vale só para a página aberta.
        try { return localStorage.getItem(chave) === "alto"; } catch { return false; }
    }

    function aplicar(ativo) {
        if (ativo) pagina.dataset.contrast = "high";
        else delete pagina.dataset.contrast;
        for (const botao of document.querySelectorAll("[data-alternar-contraste]")) {
            botao.setAttribute("aria-pressed", String(ativo));
        }
    }

    aplicar(lerPreferencia());
    document.addEventListener("DOMContentLoaded", () => {
        for (const botao of document.querySelectorAll("[data-alternar-contraste]")) {
            botao.hidden = false;
            botao.addEventListener("click", () => {
                const ativo = pagina.dataset.contrast !== "high";
                try { localStorage.setItem(chave, ativo ? "alto" : "padrao"); } catch { /* sem armazenamento */ }
                aplicar(ativo);
            });
        }
        aplicar(pagina.dataset.contrast === "high");
    });
    window.addEventListener("storage", ({key}) => {
        if (key === chave) aplicar(lerPreferencia());
    });
})();
