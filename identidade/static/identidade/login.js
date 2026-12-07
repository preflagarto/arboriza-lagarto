const botao = document.getElementById("alternar-senha");
const senha = document.getElementById("id_password");

botao.hidden = false;
botao.addEventListener("click", () => {
    const mostrar = senha.type === "password";
    senha.type = mostrar ? "text" : "password";
    botao.textContent = mostrar ? "Ocultar senha" : "Mostrar senha";
});
