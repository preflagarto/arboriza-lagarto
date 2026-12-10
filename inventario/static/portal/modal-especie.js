const modalEspecie = document.getElementById("formulario-especie");
const adicionarEspecie = document.getElementById("adicionar-especie");
const cancelarEspecie = document.getElementById("cancelar-especie");

if (modalEspecie.open) {
    // A edição, os links diretos e os erros de validação chegam do servidor.
    modalEspecie.close();
    modalEspecie.showModal();
    modalEspecie.querySelector('[aria-invalid="true"]')?.focus();
    modalEspecie.addEventListener("cancel", (evento) => {
        evento.preventDefault();
        window.location.replace(cancelarEspecie.href);
    });
} else {
    adicionarEspecie.addEventListener("click", (evento) => {
        if (evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;
        evento.preventDefault();
        modalEspecie.showModal();
    });
    cancelarEspecie.addEventListener("click", (evento) => {
        evento.preventDefault();
        modalEspecie.close();
    });
    modalEspecie.addEventListener("close", () => {
        modalEspecie.querySelector("form").reset();
        adicionarEspecie.focus();
    });
}
