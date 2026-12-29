"use strict";
for (const campo of document.querySelectorAll("[data-campo-fotos]")) {
    const entrada = campo.querySelector('input[type="file"]');
    const lista = campo.querySelector("[data-descricoes]");
    const formatos = ["image/jpeg", "image/png", "image/webp"];
    const limite = 5 * 1024 * 1024;

    entrada.addEventListener("change", () => {
        for (const imagem of lista.querySelectorAll("img")) URL.revokeObjectURL(imagem.src);
        lista.replaceChildren();
        // Cada arquivo precisa de uma descrição na mesma posição, mesmo quando ela fica vazia.
        Array.from(entrada.files).forEach((arquivo, indice) => {
            const item = document.createElement("div");
            const conteudo = document.createElement("div");
            const rotulo = document.createElement("label");
            const texto = document.createElement("input");
            const aceito = formatos.includes(arquivo.type) && arquivo.size <= limite;
            item.className = "campo-fotos__item";
            if (aceito) {
                const imagem = document.createElement("img");
                imagem.src = URL.createObjectURL(arquivo);
                imagem.alt = "";
                item.append(imagem);
            }
            texto.id = `descricao-foto-${indice}`;
            texto.name = "descricoes";
            texto.type = "text";
            texto.maxLength = 255;
            rotulo.htmlFor = texto.id;
            rotulo.textContent = `Descrição da foto ${indice + 1} (${arquivo.name})`;
            conteudo.append(rotulo, texto);
            if (!aceito) {
                const aviso = document.createElement("p");
                aviso.id = `${texto.id}-aviso`;
                aviso.className = "campo-fotos__aviso";
                aviso.textContent = "Este arquivo não será aceito. Escolha uma foto JPEG, PNG ou WebP de até 5 MB.";
                texto.setAttribute("aria-describedby", aviso.id);
                conteudo.append(aviso);
            }
            item.append(conteudo);
            lista.append(item);
        });
    });
}
