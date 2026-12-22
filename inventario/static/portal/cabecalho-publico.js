(() => {
    const cabecalho = document.querySelector(".site-header");
    if (!cabecalho) return;

    const atalhos = document.querySelector(".atalhos-portal");
    const pagina = document.documentElement;
    const telaCompacta = window.matchMedia("(max-width: 767px) and (min-height: 30rem)");
    const classeRecolhida = "site-header--recolhido";
    const deslocamentoMinimo = 8;

    function medirCabecalho() {
        pagina.style.setProperty("--altura-cabecalho", `${cabecalho.offsetHeight}px`);
    }

    medirCabecalho();
    pagina.style.setProperty("--posicao-cabecalho", "sticky");
    new ResizeObserver(medirCabecalho).observe(cabecalho);

    function posicaoDaPagina() {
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
        if (posicao <= atalhos.offsetHeight + cabecalho.offsetHeight) {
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

    document.addEventListener("focusin", ({target}) => {
        if (cabecalho.contains(target) || atalhos.contains(target)) return;

        requestAnimationFrame(() => {
            if (document.activeElement !== target || getComputedStyle(cabecalho).position !== "sticky") return;

            const bordaInferior = cabecalho.getBoundingClientRect().bottom;
            if (bordaInferior > 0 && target.getBoundingClientRect().top < bordaInferior + 8) {
                target.scrollIntoView({block: "start", behavior: "instant"});
            }
        });
    });
})();
