"use strict";
(() => {
    const erros = document.querySelector(".resumo-erros[data-focar]");
    const destino = erros || document.querySelector("[data-focar]");
    if (erros) document.title = "Erro. " + document.title;
    destino?.focus();
    // O primeiro formulário com erro pode estar abaixo da área visível.
    destino?.scrollIntoView({block: "center", behavior: "instant"});
})();
