const botaoMenu = document.getElementById("alternar-menu");

function mostrarMenu(expandido) {
    document.body.classList.toggle("menu-recolhido", !expandido);
    botaoMenu.setAttribute("aria-expanded", String(expandido));
    botaoMenu.title = expandido ? "Recolher menu" : "Expandir menu";
    botaoMenu.setAttribute("aria-label", botaoMenu.title);
}

botaoMenu.hidden = false;
mostrarMenu(!window.matchMedia("(max-width: 700px)").matches);
// O atalho do menu precisa de um destino visível.
document.querySelector('a[href="#navegacao-gestao"]')?.addEventListener("click", () => mostrarMenu(true));
botaoMenu.addEventListener("click", () => {
    mostrarMenu(botaoMenu.getAttribute("aria-expanded") !== "true");
});
