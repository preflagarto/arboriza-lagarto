"use strict";
const area = document.getElementById("mapa");
const mapa = L.map(area, {maxZoom: 19, zoomControl: false}).setView([-10.917, -37.67], 13);
L.control.zoom({zoomInTitle: "Aproximar mapa", zoomOutTitle: "Afastar mapa"}).addTo(mapa);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    referrerPolicy: "strict-origin-when-cross-origin",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">colaboradores do OpenStreetMap</a>',
}).addTo(mapa);

function cartao(dados) {
    const caixa = document.createElement("article");
    if (dados.foto) {
        const foto = document.createElement("img");
        foto.src = dados.foto;
        foto.alt = dados.especie;
        foto.width = 140;
        caixa.append(foto);
    }
    const nome = document.createElement("strong");
    nome.textContent = dados.especie;
    const estado = document.createElement("p");
    estado.textContent = dados.rotulo;
    const ficha = document.createElement("a");
    ficha.href = dados.url;
    ficha.textContent = "Ver ficha " + dados.codigo;
    caixa.append(nome, estado, ficha);
    return caixa;
}

async function mostrarCatalogo() {
    const aviso = document.getElementById("situacao");
    try {
        const resposta = await fetch(area.dataset.pontos + location.search);
        if (!resposta.ok) throw new Error();
        const dados = await resposta.json();
        const grupo = L.markerClusterGroup({
            chunkedLoading: true,
            animate: false,
            chunkProgress(processados, total) {
                if (processados === total) aviso.textContent = total + " árvores no mapa.";
            },
        });
        const marcadores = dados.features.map(({geometry, properties}) => {
            const [lon, lat] = geometry.coordinates;
            const icone = L.divIcon({className: "marcador ponto " + properties.estado, iconSize: [18, 18]});
            return L.marker([lat, lon], {icon: icone, title: properties.especie + " · " + properties.rotulo})
                .bindPopup(() => cartao(properties));
        });
        mapa.addLayer(grupo);
        grupo.addLayers(marcadores);
        if (marcadores.length) {
            const limites = L.latLngBounds(marcadores.map(marcador => marcador.getLatLng()));
            mapa.fitBounds(limites, {maxZoom: 16, animate: false});
        } else {
            aviso.textContent = "0 árvores no mapa.";
        }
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
