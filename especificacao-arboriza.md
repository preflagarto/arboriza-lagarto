# Especificação de replicação — Arboriza, Portal Público de Arborização Urbana (Lagarto/SE)

> **Instrução para a LLM:** reproduza esta página **exatamente** como descrito. Não invente seções, cores, fontes, ícones ou textos. Quando um valor estiver especificado (px, rem, hex, peso, ordem), use-o literalmente. Entregue **um único arquivo `index.html`** autocontido (CSS em `<style>`, JS em `<script>`), sem frameworks e sem Tailwind. Idioma: **pt-BR**. Imagens ficam em `./img/`.

---

## 1. Dependências externas (somente estas)

```html
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Alata&family=Instrument+Sans:ital,wght@0,400;0,600;0,700;1,400&family=Spline+Sans+Mono:wght@500&display=swap" rel="stylesheet" />
<script src="https://unpkg.com/lucide@0.469.0/dist/umd/lucide.min.js"></script>
```

- Ícones: Lucide via `<i data-lucide="nome" class="icon" aria-hidden="true"></i>` e `lucide.createIcons()` no fim do script. **Todo ícone é decorativo** (`aria-hidden="true"`); o significado sempre vem de texto visível.
- Elemento `<html>`: `lang="pt-BR" data-theme="light" data-contrast="normal" data-scale="1"`.

---

## 2. Tokens de design (CSS custom properties)

### 2.1 Tema claro — `:root`

| Token | Valor |
|---|---|
| `--primary` / `--on-primary` | `#005127` / `#FFFFFF` |
| `--primary-container` / `--on-primary-container` | `#1B6B3A` / `#FFFFFF` |
| `--secondary` | `#48654E` |
| `--secondary-container` / `--on-secondary-container` | `#CAEBCD` / `#1B3622` |
| `--error` / `--error-container` / `--on-error-container` | `#BA1A1A` / `#FFDAD6` / `#93000A` |
| `--warning` / `--warning-container` | `#7A5100` / `#FFE9C2` |
| `--success` | `#1B6B3A` |
| `--background` / `--on-background` | `#FFFFFF` / `#181D18` |
| `--surface` | `#F7FAF3` |
| `--surface-lowest` | `#FFFFFF` |
| `--surface-low` | `#F1F5ED` |
| `--surface-container` | `#EBEFE8` |
| `--surface-highest` | `#E0E4DD` |
| `--on-surface` / `--on-surface-variant` | `#181D18` / `#404940` |
| `--outline` / `--outline-variant` | `#707A6F` / `#BFC9BD` |
| `--inverse-surface` / `--inverse-on-surface` / `--inverse-primary` | `#2D322D` / `#EEF2EB` / `#8AD89C` |
| `--focus` / `--focus-halo` | `#005127` / `#FFD54A` |

Demais tokens em `:root`:

```css
--r-sm: 4px; --r: 8px; --r-md: 12px; --r-lg: 16px; --r-full: 9999px;
--t-state: 120ms ease-out;
--t-enter: 220ms cubic-bezier(0.2,0,0,1);
--shadow-float: 0 1px 2px rgba(24,29,24,.06), 0 8px 24px rgba(24,29,24,.08);
--border-w: 1px;
--divider-w: 2px;
--divider-color: var(--outline);
--divider: var(--divider-w) solid var(--divider-color);
--divider-accent: 4px solid var(--primary);
--font-display: "Alata", system-ui, sans-serif;
--font-sans: "Instrument Sans", system-ui, sans-serif;
--font-mono: "Spline Sans Mono", ui-monospace, monospace;
```

### 2.2 Tema escuro — `[data-theme="dark"]`

`--primary #8AD89C`, `--on-primary #003919`, `--primary-container #1B6B3A`, `--on-primary-container #FFFFFF`, `--secondary #AFCFB2`, `--secondary-container #314D37`, `--on-secondary-container #CAEBCD`, `--error #FFB4AB`, `--error-container #93000A`, `--on-error-container #FFDAD6`, `--warning #FFD48A`, `--warning-container #4A3300`, `--success #8AD89C`, `--background #101410`, `--on-background #E0E4DD`, `--surface #101410`, `--surface-lowest #181D18`, `--surface-low #1C211C`, `--surface-container #272B27`, `--surface-highest #313631`, `--on-surface #E0E4DD`, `--on-surface-variant #C9D3C7`, `--outline #99A399`, `--outline-variant #404940`, `--inverse-surface #E0E4DD`, `--inverse-on-surface #2D322D`, `--inverse-primary #1C6C3B`, `--focus #8AD89C`, `--focus-halo #101410`, `--shadow-float: 0 8px 24px rgba(0,0,0,.4)`.

### 2.3 Alto contraste claro — `[data-contrast="high"]`

`--primary #00341A`, `--on-primary #FFFFFF`, `--primary-container #00341A`, `--secondary #000000`, `--secondary-container #FFFFFF`, `--on-secondary-container #000000`, `--error #8A0000`, `--error-container #FFFFFF`, `--on-error-container #8A0000`, `--warning #4D3300`, `--warning-container #FFFFFF`, `--success #00341A`, todos os `--background`/`--surface*` = `#FFFFFF`, `--on-background`/`--on-surface`/`--on-surface-variant` = `#000000`, `--outline`/`--outline-variant` = `#000000`, `--inverse-surface #000000`, `--inverse-on-surface #FFFFFF`, `--inverse-primary #FFE066`, `--focus #000000`, `--focus-halo #FFD54A`, **`--border-w: 2px; --divider-w: 3px; --shadow-float: none`**.

### 2.4 Alto contraste escuro — `[data-theme="dark"][data-contrast="high"]`

`--primary #FFE066`, `--on-primary #000000`, `--primary-container #000000`, `--on-primary-container #FFFFFF`, `--secondary #FFFFFF`, `--secondary-container #000000`, `--on-secondary-container #FFFFFF`, `--error #FF9C9C`, `--error-container #000000`, `--on-error-container #FF9C9C`, `--warning #FFE066`, `--warning-container #000000`, `--success #9CFFB3`, todos os `--background`/`--surface*` = `#000000`, textos = `#FFFFFF`, `--outline`/`--outline-variant` = `#FFFFFF`, `--inverse-surface #FFFFFF`, `--inverse-on-surface #000000`, `--inverse-primary #00341A`, `--focus #FFE066`, `--focus-halo #000000`.

### 2.5 Escala de texto

```css
html { font-size: calc(112.5% * var(--scale, 1)); background: var(--background); scroll-padding-top: 120px; }
[data-scale="0.9"]{--scale:.9} [data-scale="1.15"]{--scale:1.15} [data-scale="1.3"]{--scale:1.3}
```

A base é **18px** (112,5%). Todas as medidas tipográficas usam `rem` para escalar.

---

## 3. Tipografia

| Uso | Família | Tamanho | Altura de linha | Peso | Extra |
|---|---|---|---|---|---|
| `body` | Instrument Sans | 1rem | 1.6 | 400 | `-webkit-font-smoothing: antialiased` |
| `h1` | Alata | 1.78rem (≥768px: 2.45rem) | 1.25 (≥768px: 1.2) | 400 | letter-spacing −0.25px (≥768px: −0.5px) |
| `h2` | Alata | 1.5rem (≥768px: 1.78rem) | 1.3 | 400 | — |
| `h3` | Instrument Sans | 1.1rem | 1.4 | 600 | — |
| `.mono` | Spline Sans Mono | .85rem | herda | 500 | `font-variant-numeric: tabular-nums` |
| `.sci` (nome científico) | herda | — | — | — | `font-style: italic` |

Todos os `h1–h3`: `margin:0; color: var(--on-surface); text-wrap: balance`. `p`: `margin:0; text-wrap: pretty`.
Links: `color: var(--primary); text-decoration: underline; text-underline-offset: 3px; text-decoration-thickness: 2px` (links **sempre sublinhados**).

---

## 4. Sistema de divisórias (elemento de destaque do layout)

As divisórias são **o elemento visual principal** da página. Existem 4 tipos, e a regra de uso é estrita:

| Tipo | Valor | Onde usar |
|---|---|---|
| **Divisória de acento** `--divider-accent` | `4px solid var(--primary)` | Borda inferior do cabeçalho; borda superior de cada card de métrica; borda superior do rodapé |
| **Divisória forte** `--divider` | `2px solid var(--outline)` (3px no alto contraste) | Base do hero; abaixo do bloco título+botões do hero; borda superior e inferior da seção do catálogo; abaixo de cada cabeçalho de seção; abaixo do `dt` de cada métrica; entre a imagem e o corpo e entre o corpo e o rodapé de cada card de espécie; grade interna da ficha técnica; abaixo do título de cada painel; divisor vertical entre logo e nome da marca |
| **Marcador de seção** | Barra de 96px de largura, altura `calc(var(--divider-w) + 2px)`, cor `var(--primary)` | Sobreposta ao início (lado esquerdo) da divisória forte de cada `.section-head`, via `::after` com `position:absolute; left:0; bottom: calc(var(--divider-w) * -1 - 1px)` |
| **Divisória tracejada leve** | `1px dashed var(--outline-variant)` | Entre itens da lista de distribuição por bairro (`li + li`, com `padding-top: 18px`) |
| **Divisória no rodapé escuro** | `2px solid color-mix(in srgb, var(--inverse-on-surface) 45%, transparent)` horizontal; `30%` para as verticais entre colunas | Abaixo da faixa de identificação, acima da linha final, e verticais entre colunas de links (no mobile ≤640px viram horizontais) |

Bordas de **contorno de cartões** (não são divisórias) continuam sutis: `var(--border-w) solid var(--outline-variant)`.

---

## 5. Espaços para logos (placeholders obrigatórios)

As logos **não devem ser inseridas**. No lugar, use caixas tracejadas que serão trocadas por `<img>` depois. Cada uma tem `role="img"` e `aria-label` descritivo, e um comentário HTML acima indicando o tamanho.

```css
.logo-slot { flex-shrink:0; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:2px; text-align:center;
  border:2px dashed var(--outline); border-radius:var(--r); background:var(--surface-low); color:var(--on-surface-variant);
  font:700 .55rem/1.2 var(--font-sans); letter-spacing:0; text-transform:uppercase; padding:4px; overflow:hidden; }
.logo-slot small { font:500 .6rem/1.2 var(--font-mono); text-transform:none; }
.logo-slot--brasao { width:56px; height:56px; }
.logo-slot--brasao-footer { width:64px; height:64px; }
.logo-slot--selo { width:280px; max-width:100%; height:64px; }
.site-footer .logo-slot { background:transparent; border-color:var(--inverse-on-surface); color:var(--inverse-on-surface); }
```

| Slot | Local | Tamanho | Texto interno | `aria-label` |
|---|---|---|---|---|
| Brasão | Cabeçalho, à esquerda do nome | 56×56 | `Brasão` + `<small>56×56</small>` | "Espaço reservado para o brasão do município" |
| Brasão (negativo) | Rodapé, faixa de identificação | 64×64 | `Brasão` + `<small>64×64</small>` | idem |
| Selo SEMDU + Prefeitura | Rodapé, à direita da faixa | 280×64, horizontal | `Selo SEMDU + Prefeitura` + `<small>280×64 · horizontal</small>` | "Espaço reservado para o selo SEMDU e Prefeitura" |

Quando a logo real entrar: o brasão usa `alt="Brasão do Município de Lagarto"`; o selo usa `alt="SEMDU — Secretaria Municipal de Desenvolvimento Urbano e Prefeitura de Lagarto"`. Se o selo tiver fundo branco, coloque-o sobre uma placa `#FFFFFF` com `padding: 10px 14px; border-radius: 8px` no rodapé escuro.

---

## 6. Estrutura da página (ordem exata)

Container padrão: `.container { width:100%; max-width:1280px; margin:0 auto; padding:0 24px; }`. Ícones: `.icon { width:1.25em; height:1.25em; flex-shrink:0; stroke-width:2.25 }`.

### 6.0 Link de pular
Primeiro elemento do `body`: `<a class="skip-link" href="#conteudo">Pular para o conteúdo principal</a>`. Fica em `top:-100px`; no `:focus` vai para `top:12px`. Fundo `--primary`, texto `--on-primary`, `padding 12px 20px`, raio 8px, peso 700.

### 6.1 Barra de acessibilidade (`div.a11y-bar`, `role="region"`, `aria-label="Opções de acessibilidade"`)
- Fundo `--inverse-surface`, texto `--inverse-on-surface`, fonte .85rem. Container em flex, `justify-content: space-between`, `flex-wrap`, `gap 8px 24px`, `padding-block 8px`.
- Esquerda: `<nav aria-label="Atalhos de teclado">` com 3 links separados por " · ": `Conteúdo [Alt+1]` → `#conteudo`, `Espécies [Alt+2]` → `#catalogo-especies`, `Rodapé [Alt+3]` → `#rodape`.
- Direita: grupo `role="group" aria-label="Tamanho do texto"` com 4 botões `A−`, `A`, `A+`, `A++` (`data-scale-btn` = `0.9`, `1`, `1.15`, `1.3`; `aria-label` = "Diminuir texto", "Texto padrão", "Aumentar texto", "Aumentar muito o texto"; `aria-pressed`, `A` começa `true`). Depois os botões `#btn-contrast` (ícone `contrast`, "Alto contraste") e `#btn-theme` (ícone `moon`, "Modo escuro"), ambos com `aria-pressed="false"`.
- `.a11y-btn`: `min-width:44px; min-height:44px; padding:0 12px; border-radius:8px; border:1px solid currentColor; background:transparent; font:600 .85rem/1`. Hover: `background: color-mix(in srgb, currentColor 14%, transparent)`. `[aria-pressed="true"]`: fundo `--inverse-on-surface`, texto `--inverse-surface`.

### 6.2 Cabeçalho (`header.site-header`)
- `position: sticky; top:0; z-index:30; background: var(--surface-lowest); border-bottom: var(--divider-accent)`.
- Container: flex, `flex-wrap`, `space-between`, `gap 12px 24px`, `padding-block 12px`.
- **Marca** (`a.brand href="#conteudo"`, flex, gap 14px, sem sublinhado): `[slot brasão 56×56]` → `span.brand-divider` (largura `var(--divider-w)`, `align-self: stretch`, cor `--divider-color`) → bloco de texto:
  - Linha 1: `<strong>Arboriza</strong>` (Alata, 1.45rem, cor `--primary`) + pílula `pill-ok` "Lagarto • SE".
  - Linha 2: "Portal público de arborização urbana" (.8rem, `--on-surface-variant`).
- **Direita**: `<nav aria-label="Navegação principal">` com `ul` de links: "Visão geral" (`#conteudo`, `aria-current="true"`), "Espécies nativas" (`#catalogo-especies`), "Transparência" (`#transparencia`). Links: `min-height 44px; padding 0 14px; radius 8px; 600 .9rem; sem sublinhado`. Hover: `--surface-container`. Atual: fundo `--secondary-container`, texto `--on-secondary-container`, sublinhado com offset 6px.
- Depois, botão `.btn.btn-outline` com ícone `log-in` e texto "Entrar".

### 6.3 `<main id="conteudo" tabindex="-1">`

#### 6.3.1 Hero (`section.hero`, `aria-labelledby="hero-title"`)
- Fundo `--surface`, `border-bottom: var(--divider)`, `padding: 48px 0`. Container em coluna, gap 40px.
- `.hero-top`: grid (≥1024px: `2fr 1fr`, `align-items: end`, botões alinhados à direita), gap 24px, **`padding-bottom: 32px; border-bottom: var(--divider)`**.
  - Coluna 1 (flex coluna, gap 16px): eyebrow (ícone `trees` + "Secretaria Municipal de Desenvolvimento Urbano"; .8rem, 700, `letter-spacing .5px`, maiúsculas, cor `--primary`) → `h1#hero-title` "Catálogo público das árvores de Lagarto" → parágrafo 1.1rem `--on-surface-variant`, `max-width: 60ch`: "Acompanhe o mapeamento georreferenciado, a saúde fitossanitária e a preservação das espécies nativas em praças, avenidas e bairros do município."
  - Coluna 2 (`.btn-row`): `a.btn.btn-primary` (ícone `leaf`) "Explorar espécies" → `#catalogo-especies`; `a.btn.btn-outline` "Ver indicadores" → `#transparencia`.
- **Métricas** `<dl class="metrics" aria-label="Indicadores da arborização">`: grid `repeat(auto-fit, minmax(230px, 1fr))`, gap 16px. Cada `.metric`: fundo `--surface-lowest`, borda 1px `--outline-variant`, **`border-top: var(--divider-accent)`**, raio 16px, padding 24px, flex coluna gap 12px.
  - `dt`: flex `space-between`, 600 .95rem `--on-surface-variant`, ícone em `--primary` à direita, **`padding-bottom:12px; border-bottom: var(--divider)`**.
  - `dd`: `.value` (Alata 2rem, lh 1.1, tabular-nums) + `.note` (.85rem `--on-surface-variant`). A nota "up" é `--primary`, 600, com ícone `trending-up`.

| dt | ícone | valor | nota |
|---|---|---|---|
| Árvores catalogadas | `trees` | 14.820 | ↗ +412 no trimestre (classe `up`) |
| Espécies nativas | `sprout` | 68,4% | 94 espécies |
| Índice fitossanitário | `badge-check` | 92,4% | em estado saudável |
| Setores mapeados | `map` | 18 | bairros e povoados |

#### 6.3.2 Catálogo (`section#catalogo-especies.section.section-alt`, `aria-labelledby="cat-title"`)
- `.section { padding: 56px 0 }`; `.section-alt { background: var(--surface); border-block: var(--divider) }`.
- `.section-head`: flex `space-between`, `align-items:end`, wrap, gap `16px 24px`, `margin-bottom: 28px`, **`padding-bottom: 24px; border-bottom: var(--divider); position: relative`** + marcador de seção `::after` (ver §4).
  - Esquerda: `h2#cat-title` "Catálogo de espécies em Lagarto" + parágrafo (`--on-surface-variant`, `max-width 62ch`, `margin-top 8px`): "Principais espécies catalogadas nas vias públicas, praças e áreas de preservação do município."
  - Direita: `<form class="search" role="search" id="species-search" aria-label="Buscar espécies">` (`max-width 420px`) com `<label for="species-input">Buscar espécie</label>` visível e campo: wrapper `.search-field` (borda 2px `--outline`, raio 8px, `min-height 52px`, padding `0 14px`, ícone `search`) + `input#species-input type="search" placeholder="Nome popular ou científico" autocomplete="off"`. `:focus-within`: borda `--primary` + `box-shadow: 0 0 0 3px var(--focus-halo)`.
- `<p class="result-count mono" id="result-count" aria-live="polite">Mostrando 4 de 4 espécies</p>` (.9rem, `--on-surface-variant`, `margin-bottom: 16px`).
- `<ul class="species-grid" id="species-grid">`: grid `repeat(auto-fill, minmax(260px, 1fr))`, gap 20px, sem marcadores. Cada `li > article.species-card[data-species][data-tree]`:
  - Card: fundo `--surface-lowest`, borda 1px `--outline-variant`, raio 16px, `overflow:hidden`, flex coluna. Hover: borda `--primary` + `--shadow-float`. `.is-selected`: borda `--primary` + `box-shadow: inset 0 0 0 2px var(--primary)`.
  - `img` com `aspect-ratio: 4/3; object-fit: cover`, **`border-bottom: var(--divider)`**.
  - `.species-body` (padding `20px 20px 16px`, gap 10px, `flex:1`): `header` com `h3` (1.2rem) + `p.sci` (.9rem) à esquerda e pílula à direita → `p.desc` (.95rem `--on-surface-variant`).
  - `footer.species-foot`: fundo `--surface-low`, **`border-top: var(--divider)`**, padding `12px 20px`, flex `space-between`. Esquerda: `span.mono` em `--primary` com a contagem. Direita: `button.link-btn[data-select-tree][aria-controls="ficha"]` "Ver ficha" + `<span class="sr-only"> do/da {espécie}</span>`. O `.link-btn` tem `min-height 44px`, padding `0 12px`, `margin-right -12px`, sublinhado 2px; hover com fundo `--secondary-container`.

| Ordem | Nome | Científico | Pílula (ícone) | Descrição | Contagem | `data-tree` | Imagem / alt |
|---|---|---|---|---|---|---|---|
| 1 | Ipê-roxo | Handroanthus impetiginosus | Nativa (`sprout`) | Árvore de porte médio a grande, resistente à seca e com floração roxa marcante nas praças centrais. | 1.240 exemplares | LAG-04812 | `./img/ipe-roxo.png` — "Ipê-roxo em floração em praça pública" |
| 2 | Craibeira | Tabebuia aurea | Nativa (`sprout`) | Espécie típica do Nordeste brasileiro, adaptada ao clima de Lagarto e ideal para sombreamento urbano. | 985 exemplares | LAG-03109 | `./img/craibeira.png` — "Craibeira com flores amarelas sob céu claro" |
| 3 | Oiti | Licania tomentosa | Nativa (`sprout`) | Copa densa e perene muito utilizada em avenidas de grande circulação para redução de ilhas de calor. | 2.410 exemplares | LAG-05240 | `./img/oiti.png` — "Oiti com copa densa e verde em calçada urbana" |
| 4 | Pau-brasil | Paubrasilia echinata | Protegida (`shield-check`) | Espécie protegida com acompanhamento prioritário da SEMDU em áreas de educação ambiental. | 318 exemplares | LAG-06021 | `./img/pau-brasil.png` — "Pau-brasil em parque público ensolarado" |

`data-species` deve conter nome popular (com e sem acento/hífen), científico e categoria em minúsculas, ex.: `"ipê-roxo ipe roxo handroanthus impetiginosus nativa"`.

- Estado vazio: `<p class="empty" id="empty" hidden>Nenhuma espécie encontrada. Tente outro nome popular ou científico.</p>` (padding 32px, centralizado, borda 2px tracejada `--outline`, raio 16px).
- **Ficha técnica** `<section class="ficha" id="ficha" tabindex="-1" aria-live="polite" aria-labelledby="ficha-title" hidden>` (`margin-top: 32px`, fundo `--surface-lowest`, borda 1px `--outline-variant`, raio 16px, `--shadow-float`, animação de entrada de 220ms: opacidade 0→1 e `translateY(8px)`→0):
  - `.ficha-head`: fundo `--primary-container` (alto contraste: `--primary`), texto `--on-primary-container`, padding `20px 24px`, flex `space-between`. Esquerda: `h3#ficha-title` (Alata 1.45rem, 400) + `p.sci#ficha-sci`. Direita: `span.code#ficha-code` (mono .85rem, padding `4px 10px`, borda 1.5px `currentColor`, raio 4px) + `span#ficha-status` (pílula).
  - `dl.ficha-grid`: grid `repeat(auto-fit, minmax(180px, 1fr))`, `gap:0`, `overflow:hidden`, **`border-bottom: var(--divider)`**. Cada `div`: padding `16px 24px`, **`border-right` e `border-bottom: var(--divider)`**, `margin: 0 calc(var(--divider-w) * -1) calc(var(--divider-w) * -1) 0` (para fundir as linhas numa grade contínua). `dt`: .8rem, 700, maiúsculas, `letter-spacing .3px`, `--on-surface-variant`. `dd`: 600, `margin-top 4px`. Campos na ordem: Localização, Origem, Altura, Diâmetro da copa, Última vistoria, Coordenadas (mono).
  - `.ficha-notes`: padding `20px 24px`, flex gap 12px, ícone `clipboard-list` em `--primary` + `p#ficha-notes`.

#### 6.3.3 Transparência (`section#transparencia.section`, `aria-labelledby="transp-title"`)
- Container `.transp`: grid, gap 32px; ≥1024px `5fr 7fr`, `align-items: start`.
- **Coluna 1** (flex coluna, gap 16px): `h2#transp-title` "Transparência e cobertura arbórea por bairro" → parágrafo `--on-surface-variant`: "O inventário aberto permite que qualquer cidadão, pesquisador ou gestor acompanhe onde há maior densidade arbórea e quais setores recebem novos plantios pela Secretaria Municipal de Desenvolvimento Urbano." → painel suave → botão.
  - `.panel.panel-soft` (fundo `--surface-low`, borda 1px `--outline-variant`, raio 16px, padding 24px, flex coluna gap 16px):
    - `.goal-head` (ícone `clipboard-check` em `--primary` + `h3` "Meta de plantio 2026"), **`padding-bottom: 12px; border-bottom: var(--divider)`**.
    - Parágrafo: "1.420 de 2.000 novas mudas nativas plantadas e georreferenciadas até novembro de 2026."
    - Barra: `div.bar role="progressbar" aria-label="Meta de plantio 2026" aria-valuemin="0" aria-valuemax="2000" aria-valuenow="1420" aria-valuetext="1.420 de 2.000 mudas, 71%"` com `<span style="width:71%">`. `.bar`: altura 14px, fundo `--surface-highest`, borda 1px `--outline-variant`, raio pílula; preenchimento `--primary`.
    - `.goal-foot` (flex `space-between`, 600): "71% concluído" | `span.mono` em `--primary` "faltam 580 mudas".
  - `a.btn.btn-outline` (ícone `download`) "Exportar dados abertos", `align-self: flex-start`.
- **Coluna 2** `.panel` (fundo `--surface-lowest`):
  - `.panel-title` (flex `space-between`, **`padding-bottom:16px; border-bottom: var(--divider)`**): `h3` "Distribuição nos principais setores" | `span.tag` (.8rem 600 `--on-surface-variant`) "Inventário 2026".
  - `ul.dist` (flex coluna, gap 18px). Cada `li`: `.row` (nome em 600 à esquerda, `span.mono` `--on-surface-variant` à direita) + `div.bar.bar-sm aria-hidden="true"` (altura 10px). **`li + li { padding-top: 18px; border-top: 1px dashed var(--outline-variant) }`**.

| Bairro | Valor | Largura da barra |
|---|---|---|
| Centro | 3.410 árvores | 88% |
| Ademar de Carvalho | 2.180 árvores | 64% |
| Jardim Campo Novo | 1.845 árvores | 54% |
| Alto da Boa Vista | 1.490 árvores | 44% |

### 6.4 Rodapé (`footer.site-footer#rodape`)
- Fundo `--inverse-surface`, texto `--inverse-on-surface`, padding `48px 0 32px`, **`border-top: var(--divider-accent)`**. Container em coluna, gap 32px.
- `.footer-top` (flex `space-between`, wrap, gap 24px, **`padding-bottom: 32px; border-bottom: 2px solid color-mix(in srgb, var(--inverse-on-surface) 45%, transparent)`**):
  - `.footer-id` (flex, gap 16px): [slot brasão 64×64] + `strong` (1.05rem) "Projeto Arboriza — Prefeitura Municipal de Lagarto" + `span` (.85rem, opacidade .92) "Secretaria Municipal de Desenvolvimento Urbano (SEMDU) • Transparência ambiental".
  - [slot selo 280×64].
- `.footer-cols`: grid `repeat(auto-fit, minmax(190px, 1fr))`, gap 24px. **`> div + div { border-left: 2px solid color-mix(... 30%); padding-left: 24px }`**; em ≤640px trocar por `border-top` com `padding-top: 20px` e sem `border-left`. Cada coluna: `h2` (Instrument Sans 700 .95rem, cor herdada, `margin-bottom 8px`) + `ul` sem marcadores; links com `min-height: 36px`, cor herdada, sublinhados.
  - **Arboriza:** Catálogo de espécies (`#catalogo-especies`), Indicadores (`#transparencia`), Registrar ocorrência (`#rodape`).
  - **Transparência:** Dados abertos, Relatórios anuais, Legislação ambiental (todos `#rodape`).
  - **Acessibilidade:** Declaração de acessibilidade, Atalhos de teclado (`#rodape`), VLibras (`https://www.gov.br/governodigital/pt-br/acessibilidade-e-usuario/vlibras`).
- `p.footer-bottom` (.85rem, `padding-top 20px`, **`border-top: 2px solid color-mix(... 45%)`**): "Prefeitura Municipal de Lagarto · SEMDU · 2026".
- No rodapé e na barra de acessibilidade, o foco usa `outline-color: var(--inverse-primary); box-shadow: none`.

---

## 7. Componentes reutilizáveis

**Botões** `.btn`: `inline-flex; align-items:center; justify-content:center; gap:8px; min-height:48px; padding:0 20px; border-radius:8px; border:2px solid transparent; font:600 .95rem/1 var(--font-sans); white-space:nowrap; sem sublinhado; transition de background/color/border-color em var(--t-state)`.
- `.btn-primary`: fundo `--primary`, texto `--on-primary`; hover `color-mix(in srgb, var(--primary) 84%, var(--on-background))`.
- `.btn-outline`: fundo `--surface-lowest`, texto e borda `--primary`; hover fundo `--secondary-container`, texto `--on-secondary-container`.
- `.btn-row`: flex, wrap, gap 12px.

**Pílulas** `.pill`: `inline-flex; gap:6px; padding:3px 12px; border-radius:9999px; font:600 .75rem/1.5; letter-spacing:.2px; border:1.5px solid; nowrap`; ícone 1em.
- `.pill-ok`: fundo `--secondary-container`, texto `--on-secondary-container`, borda `--success`. Ícone `leaf`.
- `.pill-warn`: fundo `--warning-container`, texto e borda `--warning`. Ícone `triangle-alert`.
- `.pill-risk`: fundo `--error-container`, texto `--on-error-container`, borda `--error`. Ícone `octagon-alert`.

**Status nunca depende só de cor:** toda pílula tem ícone + texto.

---

## 8. Acessibilidade (requisitos obrigatórios)

1. Base de 18px e 4 níveis de escala (0.9 / 1 / 1.15 / 1.3).
2. Alvos de toque com pelo menos 44×44px (botões A11y, links do menu, `.link-btn`); botões principais com 48px.
3. Foco global: `:focus-visible { outline: 3px solid var(--focus); outline-offset: 3px; box-shadow: 0 0 0 6px var(--focus-halo); border-radius: 4px; }` (anel verde com halo amarelo).
4. Temas claro, escuro, alto contraste claro e alto contraste escuro, combináveis.
5. Link de pular conteúdo e atalhos Alt+1/2/3.
6. Landmarks: `header`, `nav` (com `aria-label` distintos), `main`, `section` com `aria-labelledby`, `footer`.
7. Busca com `label` visível; contador de resultados em `aria-live="polite"`.
8. Barra de meta com `role="progressbar"` e `aria-valuetext`; barras de bairro com `aria-hidden` (o número está em texto).
9. Botões "Ver ficha" com complemento `sr-only` do nome da espécie e `aria-controls="ficha"`.
10. `.sr-only` padrão (`position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden; clip:rect(0,0,0,0); white-space:nowrap; border:0`).
11. `[hidden] { display:none !important; }`.
12. `@media (prefers-reduced-motion: reduce)`: desligar todas as transições e animações.
13. `@media (forced-colors: active)`: `.pill, .btn, .bar, .species-card, .panel { border: 1px solid CanvasText }` e `.bar > span { background: Highlight }`.

---

## 9. Comportamento (JavaScript)

1. `lucide.createIcons()`.
2. **Escala:** clique em `[data-scale-btn]` define `html[data-scale]` e atualiza `aria-pressed` (só o clicado fica `true`).
3. **Alternâncias:** `#btn-contrast` alterna `data-contrast` entre `high` e `normal`; `#btn-theme` alterna `data-theme` entre `dark` e `light`; ambos atualizam `aria-pressed`.
4. **Atalhos:** `keydown` com `altKey` e teclas `1`/`2`/`3` → foca `#conteudo` / `#catalogo-especies` / `#rodape` (definir `tabindex="-1"` antes de `focus()`) e chamar `preventDefault()`.
5. **Busca:** no `input` (e no `submit`, com `preventDefault`), filtrar os `li` do grid comparando o texto em minúsculas com `data-species + textContent`. Atualizar `#result-count` para "Mostrando N de 4 espécies" e mostrar `#empty` quando N = 0.
6. **Ficha:** clique em `[data-select-tree]` preenche a ficha com os dados abaixo, gera a pílula de status com o ícone do tom (`ok→leaf`, `warn→triangle-alert`, `risk→octagon-alert`), chama `lucide.createIcons()` de novo, marca `.is-selected` no card correspondente, remove `hidden` da ficha, chama `scrollIntoView({block:'nearest'})` e `focus({preventScroll:true})`.

```js
const TREES = {
  'LAG-04812': { name:'Ipê-roxo', scientific:'Handroanthus impetiginosus', status:'Saudável', tone:'ok', location:'Praça Filomeno Hora', origin:'Nativa do Brasil', height:'9,4 m', crown:'6,2 m', inspection:'14/10/2026', coords:'-10,917, -37,650', notes:'Exemplar adulto sem conflito com rede elétrica, com floração ativa e solo permeável preservado no canteiro central.' },
  'LAG-03109': { name:'Craibeira', scientific:'Tabebuia aurea', status:'Saudável', tone:'ok', location:'Praça da Piedade', origin:'Nativa do Brasil', height:'8,1 m', crown:'5,5 m', inspection:'02/11/2026', coords:'-10,915, -37,654', notes:'Copa bem formada oferecendo sombreamento para área de convivência; tronco íntegro sem sinais de pragas.' },
  'LAG-05240': { name:'Oiti', scientific:'Licania tomentosa', status:'Poda programada', tone:'warn', location:'Av. Contorno', origin:'Nativa do Brasil', height:'7,8 m', crown:'6,8 m', inspection:'19/11/2026', coords:'-10,914, -37,646', notes:'Poda de elevação de copa agendada pela SEMDU para manter distância segura da iluminação pública.' },
  'LAG-06021': { name:'Pau-brasil', scientific:'Paubrasilia echinata', status:'Atenção técnica', tone:'risk', location:'Jardim Campo Novo', origin:'Nativa protegida', height:'6,3 m', crown:'4,1 m', inspection:'22/11/2026', coords:'-10,922, -37,657', notes:'Monitoramento fitossanitário em andamento para tratamento preventivo de cochonilha e reforço de tutoramento.' }
};
```

---

## 10. Regras de conteúdo

- Sentence case em títulos, botões e menus (somente a eyebrow do hero fica em maiúsculas via CSS).
- Nomes científicos sempre em itálico (`.sci`), gênero com inicial maiúscula.
- Números no padrão brasileiro: `14.820`, `68,4%`, coordenadas com vírgula decimal (`-10,917, -37,650`).
- Códigos de tombamento no formato `LAG-00000`, sempre em fonte mono.
- Verbos de ação diretos: "Explorar espécies", "Ver indicadores", "Ver ficha", "Exportar dados abertos", "Entrar".

---

## 11. Checklist de conferência

- [ ] Nenhuma logo real inserida; os 3 slots tracejados estão nas posições e tamanhos indicados.
- [ ] Cabeçalho tem borda inferior verde de 4px; rodapé tem borda superior verde de 4px; cada métrica tem topo verde de 4px.
- [ ] Toda seção com `.section-head` tem divisória de 2px com marcador verde de 96px à esquerda.
- [ ] Cards de espécie: divisória de 2px abaixo da imagem e acima do rodapé do card.
- [ ] Ficha técnica forma uma grade contínua de linhas de 2px.
- [ ] Colunas do rodapé separadas por linhas verticais (horizontais no mobile).
- [ ] No alto contraste, divisórias passam a 3px e bordas de contorno a 2px.
- [ ] Todos os botões de acessibilidade funcionam e atualizam `aria-pressed`.
- [ ] Busca filtra, contador atualiza e o estado vazio aparece.
- [ ] Fontes: apenas Alata, Instrument Sans e Spline Sans Mono.
