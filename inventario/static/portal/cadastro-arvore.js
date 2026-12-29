const formulario = document.getElementById("cadastro-arvore");
const previa = document.getElementById("previa-arvore");

function selecionado(nome) {
    const campo = formulario.elements.namedItem(nome);
    return campo.value ? campo.selectedOptions[0].textContent : "";
}

function atualizarPrevia() {
    document.getElementById("previa-especie").textContent = selecionado("especie") || "Selecione uma espécie";
    const local = [selecionado("bairro"), formulario.elements.endereco_referencia.value.trim()];
    document.getElementById("previa-local").textContent = local.filter(Boolean).join(" • ");
    const estado = selecionado("estado_fitossanitario");
    const rotulo = document.getElementById("previa-estado");
    rotulo.textContent = estado;
    rotulo.style.display = estado ? "" : "none";
}
formulario.addEventListener("input", atualizarPrevia);
atualizarPrevia();
previa.hidden = false;
