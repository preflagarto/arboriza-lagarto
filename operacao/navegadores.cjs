// Executar em homologação com uma massa de pelo menos 10.000 árvores.
const assert = require("node:assert/strict");
const { chromium, firefox, webkit } = require("playwright");

function contextoDeTeste(browser, origem, width, height) {
    return browser.newContext({
        viewport: {width, height},
        ignoreHTTPSErrors: origem === "https://localhost" && process.env.ARBORIZA_CA_LOCAL === "1",
    });
}

async function verificarTelas(browser, nome, origem, ficha) {
    for (const [width, height] of [[390, 844], [768, 1024], [1440, 900]]) {
        const contexto = await contextoDeTeste(browser, origem, width, height);
        try {
            const pagina = await contexto.newPage();
            const erros = [];
            pagina.on("pageerror", erro => erros.push(erro.message));
            for (const rota of ["/", "/transparencia/", ficha, "/mapa/", "/conta/cadastrar/"]) {
                const resposta = await pagina.goto(origem + rota, {waitUntil: "domcontentloaded"});
                assert.equal(resposta.status(), 200, rota);
                if (rota === "/mapa/") {
                    await pagina.waitForFunction(() => {
                        const total = parseInt(document.querySelector("#situacao").textContent, 10);
                        if (!(total >= 10000)) return false;
                        let agrupados = 0;
                        mapa.eachLayer(camada => {
                            if (camada instanceof L.MarkerClusterGroup) agrupados += camada.getLayers().length;
                        });
                        return agrupados === total;
                    });
                    await pagina.locator(".marker-cluster").first().waitFor();
                    const zoom = await pagina.evaluate(() => mapa.getZoom());
                    await pagina.locator(".leaflet-control-zoom-in").click();
                    await pagina.waitForFunction(anterior => mapa.getZoom() > anterior, zoom);
                    await pagina.locator(".marker-cluster").first().waitFor();
                }
                assert.ok(await pagina.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), rota);
                if (nome === "chromium" && width === 390) {
                    await pagina.addScriptTag({path: require.resolve("axe-core/axe.min.js")});
                    const falhas = await pagina.evaluate(async () => {
                        const resultado = await axe.run(document, {runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]});
                        return resultado.violations.map(regra => [regra.id, regra.nodes[0].target]);
                    });
                    assert.deepEqual(falhas, [], rota);
                }
            }
            assert.deepEqual(erros, []);
            console.log(nome, browser.version(), width, "px OK");
        } finally {
            await contexto.close();
        }
    }
}

async function medir4G(browser, origem, ficha) {
    for (const rota of ["/", "/transparencia/", ficha]) {
        const tempos = [];
        for (let i = 0; i < 3; i++) {
            const contexto = await contextoDeTeste(browser, origem, 390, 844);
            try {
                const pagina = await contexto.newPage();
                const cdp = await contexto.newCDPSession(pagina);
                await cdp.send("Network.enable");
                await cdp.send("Network.emulateNetworkConditions", {
                    offline: false, latency: 80, downloadThroughput: 4e6 / 8,
                    uploadThroughput: 1e6 / 8, connectionType: "cellular4g",
                });
                const resposta = await pagina.goto(origem + rota, {waitUntil: "load"});
                assert.equal(resposta.status(), 200);
                await pagina.waitForFunction(() => performance.getEntriesByType("navigation")[0].loadEventEnd > 0);
                tempos.push(await pagina.evaluate(() => Math.ceil(performance.getEntriesByType("navigation")[0].loadEventEnd)));
            } finally {
                await contexto.close();
            }
        }
        console.log("4G", rota, tempos, "ms");
        assert.ok(Math.max(...tempos) <= 2000, rota);
    }
}

async function main() {
    const [, , origem, uuid] = process.argv;
    if (!origem || !uuid) throw new Error("Informe a origem HTTPS e o UUID da árvore.");
    const ficha = "/arvores/" + encodeURIComponent(uuid) + "/";
    for (const [nome, motor] of Object.entries({chromium, firefox, webkit})) {
        const browser = await motor.launch();
        try {
            await verificarTelas(browser, nome, new URL(origem).origin, ficha);
            if (nome === "chromium") await medir4G(browser, new URL(origem).origin, ficha);
        } finally {
            await browser.close();
        }
    }
}

main().catch(erro => {console.error(erro); process.exitCode = 1;});
