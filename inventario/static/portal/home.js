"use strict";
(function () {
  const pins = Array.from(document.querySelectorAll(".tree-pin"));
  const filterChips = Array.from(document.querySelectorAll(".map-filter-chip"));
  const visibleCountEl = document.getElementById("map-visible-count");
  const resetBtn = document.getElementById("reset-map-btn");

  const codeEl = document.getElementById("tree-code");
  const nameEl = document.getElementById("tree-name");
  const scientificEl = document.getElementById("tree-scientific");
  const statusEl = document.getElementById("tree-status-badge");
  const locationEl = document.getElementById("tree-location");
  const originEl = document.getElementById("tree-origin");
  const porteEl = document.getElementById("tree-porte");
  const familiaEl = document.getElementById("tree-familia");
  const coordsEl = document.getElementById("tree-coords");
  const notesEl = document.getElementById("tree-notes");
  const urlEl = document.getElementById("tree-url");

  const badgeClasses = {
    SAUDAVEL: "badge badge--success",
    EM_TRATAMENTO: "badge badge--warning",
    RISCO_DE_QUEDA: "badge badge--error",
    SUPRIMIDA: "badge badge--neutral",
  };

  function selectPin(pin) {
    if (!pin || !codeEl) return;
    const data = pin.dataset;
    codeEl.textContent = data.treeCode || "";
    nameEl.textContent = data.treeName || "";
    scientificEl.textContent = data.treeScientific || "";
    statusEl.textContent = data.treeStatus || "";
    statusEl.className = badgeClasses[data.treeEstado] || "badge badge--neutral";
    locationEl.textContent = data.treeLocation || "";
    originEl.textContent = data.treeOrigin || "";
    porteEl.textContent = data.treePorte || "";
    familiaEl.textContent = data.treeFamilia || "";
    coordsEl.textContent = data.treeCoords || "";
    notesEl.textContent = data.treeNotes || "";
    if (urlEl && data.treeUrl) {
      urlEl.href = data.treeUrl;
    }

    pins.forEach(function (item) {
      const active = item === pin;
      item.classList.toggle("is-selected", active);
      item.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  pins.forEach(function (pin) {
    pin.addEventListener("click", function () {
      selectPin(pin);
    });
  });

  document.querySelectorAll("[data-select-tree]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetUuid = btn.dataset.selectTree;
      const matchingPin = pins.find(function (p) {
        return p.dataset.treeUuid === targetUuid;
      });
      if (matchingPin) {
        if (matchingPin.hidden) {
          const allChip = filterChips.find(function (c) {
            return c.dataset.filter === "todas";
          });
          if (allChip) allChip.click();
        }
        selectPin(matchingPin);
      }
      const mapSection = document.getElementById("mapa-interativo");
      if (mapSection) {
        mapSection.scrollIntoView({ behavior: "smooth" });
      }
    });
  });

  filterChips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      const filter = chip.dataset.filter || "todas";
      filterChips.forEach(function (item) {
        const active = item === chip;
        item.classList.toggle("is-active", active);
        item.setAttribute("aria-pressed", active ? "true" : "false");
      });

      let visible = 0;
      let firstVisible = null;
      let selectedStillVisible = false;
      pins.forEach(function (pin) {
        const show = filter === "todas" || pin.dataset.treeEstado === filter;
        pin.hidden = !show;
        if (show) {
          visible += 1;
          if (!firstVisible) firstVisible = pin;
          if (pin.classList.contains("is-selected")) selectedStillVisible = true;
        }
      });

      if (!selectedStillVisible && firstVisible) {
        selectPin(firstVisible);
      }

      if (visibleCountEl) {
        const total = visibleCountEl.dataset.total || "0";
        const pontoTexto = visible === 1 ? "ponto em destaque" : "pontos em destaque";
        const totalTexto = total === "1" ? "registro total" : "registros totais";
        visibleCountEl.textContent =
          visible + " " + pontoTexto + " • " + total + " " + totalTexto;
      }
    });
  });

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      const allChip = filterChips.find(function (c) {
        return c.dataset.filter === "todas";
      });
      if (allChip) allChip.click();
      if (pins.length > 0) {
        selectPin(pins[0]);
      }
    });
  }
})();
