"use strict";
const area = document.getElementById("mapa");
const mapa = L.map(area, {maxZoom: 19, zoomControl: false}).setView([-10.917, -37.67], 13);
L.control.zoom({zoomInTitle: "Aproximar mapa", zoomOutTitle: "Afastar mapa"}).addTo(mapa);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    referrerPolicy: "strict-origin-when-cross-origin",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">colaboradores do OpenStreetMap</a>',
}).addTo(mapa);

function criarResumo(dados, marcador) {
    const painel = document.getElementById("modelo-resumo").content.firstElementChild.cloneNode(true);
    const nome = painel.querySelector("#nome-marcador");
    painel.dataset.estado = dados.estado;
    nome.textContent = dados.especie;
    painel.querySelector("#codigo-marcador").textContent = dados.codigo;
    painel.querySelector("#cientifico-marcador").textContent = dados.cientifico;
    painel.querySelector("#estado-marcador").textContent = dados.rotulo;
    painel.querySelector("#local-marcador").textContent = [dados.endereco, dados.bairro].filter(Boolean).join(" · ");
    painel.querySelector("#ficha-marcador").href = dados.url;
    const foto = painel.querySelector("#foto-marcador");
    foto.hidden = !dados.foto;
    if (dados.foto) {
        foto.src = dados.foto;
        foto.alt = dados.especie;
    } else {
        foto.removeAttribute("src");
    }
    painel.querySelector("#fechar-resumo").addEventListener("click", () => {
        marcador.closePopup();
        (marcador.getElement() || area).focus({preventScroll: true});
    });
    return painel;
}

async function mostrarCatalogo() {
    const aviso = document.getElementById("situacao");
    const gps = document.getElementById("localizar");
    const avisoGps = document.getElementById("aviso-localizacao");
    gps.addEventListener("click", () => {
        if (!navigator.geolocation) {
            avisoGps.textContent = "Localização indisponível neste navegador.";
            return;
        }
        avisoGps.textContent = "Buscando sua localização…";
        navigator.geolocation.getCurrentPosition(({coords}) => {
            mapa.setView([coords.latitude, coords.longitude], 16);
            avisoGps.textContent = "Mapa centralizado na sua localização.";
        }, () => { avisoGps.textContent = "Não foi possível obter sua localização."; });
    });
    try {
        const resposta = await fetch(area.dataset.pontos + location.search);
        if (!resposta.ok) throw new Error();
        const dados = await resposta.json();
        const grupo = L.markerClusterGroup({chunkedLoading: true, animate: false});
        const marcadores = dados.features.map(({geometry, properties}) => {
            const [lon, lat] = geometry.coordinates;
            const descricao = properties.codigo + " · " + properties.especie + " · " + properties.rotulo;
            const icone = L.divIcon({className: "marcador ponto " + properties.estado, iconSize: [18, 18], popupAnchor: [0, -9]});
            const marcador = L.marker([lat, lon], {icon: icone, title: descricao, alt: descricao});
            marcador.bindPopup(() => criarResumo(properties, marcador), {
                className: "popup-arvore",
                closeButton: false,
                autoPanPadding: [12, 18],
            });
            marcador.on("popupopen", ({popup}) => {
                popup.getElement().querySelector("#nome-marcador").focus({preventScroll: true});
            });
            return marcador;
        });
        mapa.addLayer(grupo);
        grupo.addLayers(marcadores);
        if (marcadores.length) {
            const limites = L.latLngBounds(marcadores.map(marcador => marcador.getLatLng()));
            mapa.fitBounds(limites, {maxZoom: 16, animate: false});
        }
        function atualizarContagem() {
            const limites = mapa.getBounds();
            const total = marcadores.reduce((n, marcador) => n + Number(limites.contains(marcador.getLatLng())), 0);
            aviso.textContent = total === 1 ? "1 árvore visível" : total + " árvores visíveis";
        }
        atualizarContagem();
        mapa.on("moveend", atualizarContagem);
    } catch {
        aviso.textContent = "Não foi possível carregar os pontos. Consulte a lista de árvores.";
    }
}

if (area.dataset.pontos) {
    mostrarCatalogo();
} else if (area.hasAttribute("data-selecao")) {
    const latitude = document.getElementById("id_latitude");
    const longitude = document.getElementById("id_longitude");
    let marcador;
    function selecionar(lat, lon) {
        if (!marcador) marcador = L.marker([lat, lon]).addTo(mapa);
        marcador.setLatLng([lat, lon]);
        latitude.value = lat.toFixed(6);
        longitude.value = lon.toFixed(6);
    }
    if (latitude.value && longitude.value) {
        const lat = Number(latitude.value), lon = Number(longitude.value);
        if (Number.isFinite(lat) && Number.isFinite(lon)) {
            selecionar(lat, lon);
            mapa.setView([lat, lon], 16);
        }
    }
    mapa.on("click", evento => selecionar(evento.latlng.lat, evento.latlng.lng));
    const aviso = document.getElementById("situacao");
    document.getElementById("gps").addEventListener("click", () => {
        if (!navigator.geolocation) {
            aviso.textContent = "GPS indisponível. Selecione o ponto no mapa.";
            return;
        }
        navigator.geolocation.getCurrentPosition(({coords}) => {
            selecionar(coords.latitude, coords.longitude);
            mapa.setView([coords.latitude, coords.longitude], 17);
            aviso.textContent = "Coordenadas preenchidas.";
        }, () => { aviso.textContent = "GPS indisponível. Selecione o ponto no mapa."; });
    });
} else {
    const ponto = [Number(area.dataset.lat), Number(area.dataset.lon)];
    L.marker(ponto).addTo(mapa);
    mapa.setView(ponto, 16);
}
