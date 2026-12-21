(() => {
    const cabecalho = document.querySelector(".site-header");
    if (!cabecalho) return;

    const telaCompacta = window.matchMedia("(max-width: 767px)");
    const classeRecolhida = "site-header--recolhido";
    const deslocamentoMinimo = 8;

    function posicaoDaPagina() {
        const pagina = document.documentElement;
        return Math.max(0, Math.min(window.scrollY, pagina.scrollHeight - pagina.clientHeight));
    }

    let posicaoAnterior = posicaoDaPagina();
    let atualizacaoPendente = false;

    function exibirCabecalho() {
        cabecalho.classList.remove(classeRecolhida);
        posicaoAnterior = posicaoDaPagina();
    }

    function atualizarCabecalho() {
        atualizacaoPendente = false;
        if (!telaCompacta.matches) return;

        const posicao = posicaoDaPagina();

        // O espaço original do cabeçalho já deve ter saído da área visível.
        if (posicao <= cabecalho.offsetHeight) {
            exibirCabecalho();
            return;
        }

        const deslocamento = posicao - posicaoAnterior;
        if (Math.abs(deslocamento) < deslocamentoMinimo) return;

        posicaoAnterior = posicao;
        cabecalho.classList.toggle(classeRecolhida, deslocamento > 0);
    }

    window.addEventListener("scroll", () => {
        if (!telaCompacta.matches || atualizacaoPendente) return;

        atualizacaoPendente = true;
        window.requestAnimationFrame(atualizarCabecalho);
    }, { passive: true });

    telaCompacta.addEventListener("change", exibirCabecalho);
    window.addEventListener("pageshow", exibirCabecalho);
    cabecalho.addEventListener("focusin", exibirCabecalho);
})();
