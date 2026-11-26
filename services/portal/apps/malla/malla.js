/* Malla curricular — lógica común a todas las carreras.

   La página ver.html?c=<carrera> carga datos/<carrera>.json, que trae:
     config  título, plan, régimen (semestral/trimestral), unidad de créditos,
             áreas de formación con sus colores, notas de fuente y la clave
             con que se guarda el avance del estudiante en este navegador.
     cursos  asignaturas con semestre/trimestre, créditos, área, carril
             (lane), prerrequisitos, contenidos y aprendizajes esperados.

   Antes existían 10 copias de esta página, una por carrera, que solo
   diferían en estos datos. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[m]));
  const ROMANOS = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
                   "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX"];
  const roman = (n) => ROMANOS[n] || n;

  function mostrarError(titulo, detalle) {
    document.body.classList.remove("cargando");
    document.body.classList.add("con-error");
    $("estado").hidden = false;
    $("estado").innerHTML =
      `<div class="estado-caja"><h2>${esc(titulo)}</h2><p>${esc(detalle)}</p>` +
      `<a class="estado-btn" href="index.html">Ver todas las carreras</a></div>`;
  }

  async function iniciar() {
    const slug = new URLSearchParams(location.search).get("c") || "";
    if (!/^[a-z0-9-]+$/.test(slug)) {
      mostrarError("Carrera no indicada", "Elige una carrera desde el listado de mallas.");
      return;
    }
    let datos;
    try {
      const r = await fetch(`datos/${slug}.json`, { headers: { Accept: "application/json" } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      datos = await r.json();
    } catch (e) {
      mostrarError("No encontramos esa malla", "Puede que el enlace esté desactualizado. Elige tu carrera desde el listado.");
      return;
    }
    pintar(datos.config, datos.cursos);
  }

  function pintar(CFG, CURSOS) {
    const trimestral = CFG.regimen === "trimestral";
    const PERIODO = trimestral ? "Trimestre" : "Semestre";
    const PER_CORTO = trimestral ? "Trim" : "Sem";
    const conCreditos = !!CFG.unidadCreditos;
    const UNIDAD = conCreditos ? `créditos ${CFG.unidadCreditos}` : "";

    // ----- áreas: colores desde los datos -----
    const AREAS = {};
    const raiz = document.documentElement.style;
    CFG.areas.forEach((a) => {
      AREAS[a.id] = { label: a.nombre, short: a.corto };
      raiz.setProperty(`--a-${a.id}`, a.color);
      raiz.setProperty(`--t-${a.id}`, a.tinte);
    });
    const cvar = (a) => ({ c: `var(--a-${a})`, t: `var(--t-${a})` });

    // ----- cabecera -----
    document.title = `${CFG.titulo} · Malla curricular · SIGA-DSS`;
    $("dun").textContent = CFG.plan;
    $("titulo").textContent = CFG.titulo;
    $("grado").textContent = CFG.grado;
    $("dw-per-l").textContent = PERIODO;
    if (!conCreditos) {
      $("prog-cred-box").hidden = true;
      $("dw-cr-box").hidden = true;
    }
    $("prog-cred-l").textContent = `/ ${CURSOS.reduce((s, c) => s + (c.creditos || 0), 0)} ${UNIDAD}`;

    // ----- grafo de prerrequisitos -----
    const byCode = Object.fromEntries(CURSOS.map((c) => [c.codigo, c]));
    const PRE = Object.fromEntries(CURSOS.map((c) => [c.codigo, (c.requisitos || []).filter((p) => byCode[p])]));
    const DEP = Object.fromEntries(CURSOS.map((c) => [c.codigo, []]));
    CURSOS.forEach((c) => PRE[c.codigo].forEach((p) => DEP[p].push(c.codigo)));
    function ancestors(code) {
      const seen = new Set(), st = [...PRE[code]];
      while (st.length) { const x = st.pop(); if (seen.has(x)) continue; seen.add(x); PRE[x].forEach((y) => st.push(y)); }
      return seen;
    }
    const cardEl = {}; let drawerOpen = false; let currentCode = null;

    // ----- estadísticas -----
    const totCr = CURSOS.reduce((s, c) => s + (c.creditos || 0), 0);
    const sems = [...new Set(CURSOS.map((c) => c.semestre))].sort((a, b) => a - b);
    const stats = [[sems.length, trimestral ? "Trimestres" : "Semestres"], [CURSOS.length, "Asignaturas"]];
    if (conCreditos) stats.push([totCr, `Créditos ${CFG.unidadCreditos}`]);
    if (CFG.mostrarAnios) stats.push([(sems.length / 2).toLocaleString("es-CL"), "Años"]);
    $("stats").innerHTML = stats.map(([b, s]) => `<div class="stat"><b>${b}</b><span>${s}</span></div>`).join("");

    // ----- leyenda de áreas -----
    const legend = $("legend");
    let activeArea = null;
    Object.entries(AREAS).forEach(([k, v]) => {
      const n = CURSOS.filter((c) => c.area === k).length;
      const b = document.createElement("button");
      b.className = "chip"; b.setAttribute("aria-pressed", "false"); b.dataset.area = k;
      b.innerHTML = `<span class="dot" style="background:var(--a-${k})"></span>${esc(v.label)} <span style="color:var(--ink-faint);font-weight:600">${n}</span>`;
      b.onclick = () => toggleArea(k);
      legend.appendChild(b);
    });
    const reset = document.createElement("button");
    reset.className = "chip reset"; reset.textContent = "Mostrar todas";
    reset.style.display = "none"; reset.onclick = () => toggleArea(null);
    legend.appendChild(reset);

    const arrToggle = document.createElement("button");
    arrToggle.className = "chip"; arrToggle.style.marginLeft = "auto";
    arrToggle.setAttribute("aria-pressed", "true");
    arrToggle.innerHTML = "&#8627; Prerrequisitos";
    arrToggle.onclick = () => {
      const on = document.body.classList.toggle("no-arrows");
      arrToggle.setAttribute("aria-pressed", String(!on));
    };
    legend.appendChild(arrToggle);

    function toggleArea(k) {
      activeArea = k === activeArea ? null : k;
      document.body.classList.toggle("filtering", !!activeArea);
      reset.style.display = activeArea ? "inline-flex" : "none";
      legend.querySelectorAll(".chip[data-area]").forEach((ch) => {
        ch.setAttribute("aria-pressed", String(ch.dataset.area === activeArea));
      });
      document.querySelectorAll(".card").forEach((card) => {
        card.classList.toggle("dim", !!activeArea && card.dataset.area !== activeArea);
      });
    }

    // ----- tablero (carriles × periodos) -----
    const board = $("board");
    board.style.setProperty("--ncols", String(sems.length ? Math.max(...sems) : 1));
    board.style.setProperty("--colmin", `${CFG.columnaMin || 138}px`);
    const laneArea = []; CURSOS.forEach((c) => { laneArea[c.lane] = c.area; });
    board.style.setProperty("grid-template-rows", "auto");
    sems.forEach((s) => {
      const cr = CURSOS.filter((c) => c.semestre === s).reduce((a, c) => a + (c.creditos || 0), 0);
      const h = document.createElement("div"); h.className = "col-head";
      h.style.gridColumn = String(s + 1); h.style.gridRow = "1";
      h.innerHTML = `<span class="n"><small>${PER_CORTO}</small>${roman(s)}</span>` + (conCreditos ? `<span class="cr">${cr} cr</span>` : "");
      board.appendChild(h);
    });
    const bands = [];
    laneArea.forEach((a, i) => {
      const last = bands[bands.length - 1];
      if (last && last.area === a && last.end === i - 1) last.end = i;
      else bands.push({ area: a, start: i, end: i });
    });
    bands.forEach((b) => {
      const r1 = b.start + 2, r2 = b.end + 3;
      const tint = document.createElement("div"); tint.className = "band";
      tint.style.gridRow = `${r1} / ${r2}`; tint.style.setProperty("--bt", `var(--t-${b.area})`);
      board.appendChild(tint);
      const lab = document.createElement("div"); lab.className = "band-label";
      lab.style.gridRow = `${r1} / ${r2}`; lab.style.setProperty("--bc", `var(--a-${b.area})`);
      lab.textContent = (AREAS[b.area] || { short: b.area }).short;
      board.appendChild(lab);
    });
    CURSOS.forEach((c) => {
      const card = makeCard(c);
      card.style.gridColumn = String(c.semestre + 1);
      card.style.gridRow = String(c.lane + 2);
      board.appendChild(card);
    });

    function makeCard(c) {
      const { c: cc, t: tt } = cvar(c.area);
      const b = document.createElement("button");
      b.className = "card"; b.dataset.area = c.area; b.dataset.code = c.codigo;
      b.style.setProperty("--c", cc); b.style.setProperty("--t", tt);
      // El nombre accesible empieza con el texto visible de la tarjeta (WCAG 2.5.3) y aclara la abreviatura «cr».
      b.dataset.label = `${c.nombre} ${c.codigo}` + (conCreditos ? ` ${c.creditos} cr (créditos)` : "");
      b.setAttribute("aria-label", b.dataset.label);
      b.title = c.nombre;
      b.innerHTML = `
        <span class="chk" aria-hidden="true" title="Marcar como aprobada"></span>
        <div class="name">${esc(c.nombre)}</div>
        <div class="meta"><span class="code">${esc(c.codigo)}</span>` + (conCreditos ? ` <span class="cr">${c.creditos} cr</span>` : "") + `</div>`;
      b.onclick = () => openDrawer(c, b);
      b.querySelector(".chk").addEventListener("click", (e) => { e.stopPropagation(); toggleAprobada(c.codigo); });
      b.addEventListener("pointerenter", () => { if (!drawerOpen) highlightChain(c.codigo); });
      b.addEventListener("pointerleave", () => { if (!drawerOpen) clearHighlight(); });
      b.addEventListener("focus", () => { if (!drawerOpen) highlightChain(c.codigo); });
      b.addEventListener("blur", () => { if (!drawerOpen) clearHighlight(); });
      cardEl[c.codigo] = b;
      return b;
    }

    // ----- flechas de prerrequisitos -----
    const SVGNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(SVGNS, "svg"); svg.setAttribute("class", "arrows");
    board.appendChild(svg);
    const EDGES = [];
    CURSOS.forEach((c) => PRE[c.codigo].forEach((p) => {
      const path = document.createElementNS(SVGNS, "path"); path.setAttribute("class", "edge");
      const head = document.createElementNS(SVGNS, "polygon"); head.setAttribute("class", "head");
      svg.appendChild(path); svg.appendChild(head);
      EDGES.push({ from: p, to: c.codigo, path, head });
    }));
    function layoutArrows() {
      const br = board.getBoundingClientRect();
      const W = board.offsetWidth, H = board.offsetHeight;
      svg.setAttribute("width", W); svg.setAttribute("height", H); svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
      EDGES.forEach((e) => {
        const a = cardEl[e.from], b = cardEl[e.to]; if (!a || !b) return;
        const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
        const sx = ra.right - br.left, sy = ra.top - br.top + ra.height / 2;
        const ex = rb.left - br.left, ey = rb.top - br.top + rb.height / 2;
        const dx = Math.max(26, (ex - sx) * 0.45);
        e.path.setAttribute("d", `M ${sx} ${sy} C ${sx + dx} ${sy}, ${ex - dx} ${ey}, ${ex - 11} ${ey}`);
        const hx = ex - 11;
        e.head.setAttribute("points", `${hx - 10},${ey - 7.5} ${hx + 2},${ey} ${hx - 10},${ey + 7.5}`);
      });
    }
    window.addEventListener("resize", layoutArrows);
    if (window.ResizeObserver) new ResizeObserver(layoutArrows).observe(board);
    requestAnimationFrame(() => requestAnimationFrame(layoutArrows));
    setTimeout(layoutArrows, 350);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(layoutArrows);

    function highlightChain(code) {
      const chain = new Set([code, ...ancestors(code)]);
      const deps = new Set(DEP[code]);
      const col = `var(--a-${byCode[code].area})`;
      document.body.classList.add("focusing");
      Object.entries(cardEl).forEach(([cd, el]) => {
        el.classList.toggle("chain", chain.has(cd) && cd !== code);
        el.classList.toggle("root", cd === code);
        el.classList.toggle("dep", deps.has(cd));
      });
      EDGES.forEach((e) => {
        const on = (chain.has(e.from) && chain.has(e.to)) || (e.from === code && deps.has(e.to));
        e.path.classList.toggle("on", on); e.head.classList.toggle("on", on);
        e.path.style.stroke = on ? col : ""; e.head.style.fill = on ? col : "";
      });
    }
    function clearHighlight() {
      document.body.classList.remove("focusing");
      Object.values(cardEl).forEach((el) => el.classList.remove("chain", "root", "dep"));
      EDGES.forEach((e) => { e.path.classList.remove("on"); e.head.classList.remove("on"); e.path.style.stroke = ""; e.head.style.fill = ""; });
    }
    function chipHTML(code) {
      const c = byCode[code];
      return `<button class="prq-chip" data-code="${esc(code)}" style="--c:var(--a-${c.area})">` +
        `<span class="pc-dot" style="background:var(--a-${c.area})"></span>` +
        `<span><span class="pc-code">${esc(code)}</span> <span class="pc-name">${esc(c.nombre)}</span> <span class="pc-sem">· ${PER_CORTO[0]}${c.semestre}</span></span></button>`;
    }

    // ----- panel de detalle -----
    const drawer = $("drawer"), backdrop = $("backdrop");
    let lastFocus = null;
    function openDrawer(c, trigger) {
      lastFocus = trigger; drawerOpen = true; currentCode = c.codigo; clearHighlight();
      const { c: cc, t: tt } = cvar(c.area);
      drawer.style.setProperty("--c", cc); drawer.style.setProperty("--t", tt);
      $("dw-bar").style.background = cc;
      $("dw-tag").textContent = AREAS[c.area].label;
      $("dw-code").textContent = c.codigo;
      $("dw-name").textContent = c.nombre;
      $("dw-sem").textContent = roman(c.semestre);
      $("dw-cr").textContent = c.creditos;
      $("dw-area").textContent = AREAS[c.area].short;
      $("dw-prq").innerHTML = PRE[c.codigo].length
        ? PRE[c.codigo].map(chipHTML).join("")
        : '<p class="empty">Sin prerrequisitos · ingreso directo.</p>';
      $("dw-dep").innerHTML = DEP[c.codigo].length
        ? DEP[c.codigo].map(chipHTML).join("")
        : '<p class="empty">No es prerrequisito de otra asignatura.</p>';
      drawer.querySelectorAll(".prq-chip").forEach((ch) => ch.onclick = () => {
        const code = ch.dataset.code; openDrawer(byCode[code], cardEl[code]);
        drawer.scrollTop = 0;
      });
      const hasCont = !!(c.contenidos && c.contenidos.trim());
      $("dw-cont-sec").hidden = !hasCont;
      $("dw-cont").textContent = c.contenidos || "";
      updateDrawerAprob(c.codigo);
      const hasAE = !!(c.aprendizajes && c.aprendizajes.length);
      $("dw-ae-sec").hidden = !hasAE;
      $("dw-ae").innerHTML = hasAE ? '<ul class="ae">' + c.aprendizajes.map((a) => `<li>${esc(a)}</li>`).join("") + "</ul>" : "";
      backdrop.classList.add("show"); drawer.classList.add("show");
      drawer.setAttribute("aria-hidden", "false"); drawer.inert = false;
      document.body.style.overflow = "hidden";
      $("dw-close").focus();
    }
    function closeDrawer() {
      backdrop.classList.remove("show"); drawer.classList.remove("show");
      drawer.setAttribute("aria-hidden", "true"); drawer.inert = true; document.body.style.overflow = "";
      drawerOpen = false; clearHighlight();
      if (lastFocus) lastFocus.focus();
    }
    $("dw-close").onclick = closeDrawer;
    backdrop.onclick = closeDrawer;
    document.addEventListener("keydown", (e) => {
      if (!drawer.classList.contains("show")) return;
      if (e.key === "Escape") { closeDrawer(); return; }
      if (e.key !== "Tab") return;
      // Diálogo modal: el foco no sale del panel mientras está abierto.
      const foco = [...drawer.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((el) => !el.closest("[hidden]"));
      if (!foco.length) return;
      const primero = foco[0], ultimo = foco[foco.length - 1];
      if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus(); }
      else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus(); }
    });

    // ----- pie -----
    const sep = '<span class="sep">·</span>';
    $("foot").innerHTML = [
      `<span><b style="color:var(--ink-soft)">${CURSOS.length}</b> asignaturas</span>`,
      conCreditos ? `<span><b style="color:var(--ink-soft)">${totCr}</b> ${esc(UNIDAD)}</span>` : "",
      ...CFG.notas.map((t) => `<span>${esc(t)}</span>`),
      "<span>Pasa el cursor por una asignatura para ver su cadena de prerrequisitos · clic para el detalle</span>",
    ].filter(Boolean).join(sep);

    // ----- registro de avance -----
    // Con la Suite, el avance se guarda en la cuenta del estudiante (lo ve en
    // cualquier equipo); sin ella, en este navegador. Ver shared/espacio.js.
    // Las versiones anteriores lo guardaban solo en localStorage con la clave
    // CFG.claveAvance (+ "_" + nombre): se importa una vez y se sube a la cuenta.
    let aprobadas = new Set();
    const ESPACIO = window.SigaEspacio;
    function guardarAvance() {
      if (!ESPACIO) return;
      ESPACIO.guardar("malla", CFG.slug, { aprobadas: [...aprobadas] }, { titulo: CFG.titulo });
    }
    function saveAprob() { guardarAvance(); }
    function avanceAntiguo() {
      const claves = [CFG.claveAvance];
      try { const u = window.SuiteAuth && SuiteAuth.getUser(); if (u && u.nombre) claves.unshift(CFG.claveAvance + "_" + encodeURIComponent(u.nombre)); } catch (_e) { /* sin sesión */ }
      for (const k of claves) {
        try { const v = localStorage.getItem(k); if (v) return { clave: k, lista: JSON.parse(v) }; } catch (_e) { /* almacenamiento no disponible */ }
      }
      return null;
    }
    async function cargarAvance() {
      const guardado = ESPACIO ? await ESPACIO.leer("malla", CFG.slug) : null;
      if (guardado && guardado.datos && Array.isArray(guardado.datos.aprobadas)) {
        aprobadas = new Set(guardado.datos.aprobadas.filter((c) => byCode[c]));
      } else {
        const antiguo = avanceAntiguo();
        if (antiguo && Array.isArray(antiguo.lista)) {
          aprobadas = new Set(antiguo.lista.filter((c) => byCode[c]));
          guardarAvance();
          try { localStorage.removeItem(antiguo.clave); } catch (_e) { /* idem */ }
        }
      }
      refreshStates();
    }
    // Indicador de dónde quedó guardado el avance
    const sync = $("prog-sync");
    const TEXTOS = {
      guardando: ["Guardando…", ""],
      cuenta: ["✓ Guardado en tu cuenta", "ok"],
      local: ["Guardado solo en este navegador", "local"],
      error: ["No se pudo guardar el avance", "err"],
    };
    if (ESPACIO && sync) {
      ESPACIO.alCambiarEstado((estado) => {
        const [texto, clase] = TEXTOS[estado] || ["", ""];
        sync.textContent = texto; sync.className = "prog-sync " + clase;
      });
    }
    function toggleAprobada(code) {
      if (aprobadas.has(code)) aprobadas.delete(code); else aprobadas.add(code);
      saveAprob(); refreshStates();
    }
    function isAvailable(code) {
      if (aprobadas.has(code)) return false;
      return PRE[code].every((p) => aprobadas.has(p));
    }
    function refreshStates() {
      CURSOS.forEach((c) => {
        const el = cardEl[c.codigo]; if (!el) return;
        const done = aprobadas.has(c.codigo), avail = !done && isAvailable(c.codigo);
        el.classList.toggle("done", done);
        el.classList.toggle("avail", avail);
        el.classList.toggle("locked", !done && !avail);
        el.setAttribute("aria-label", el.dataset.label + (done ? ", aprobada" : avail ? ", cursable" : ", pendiente de prerrequisitos"));
      });
      updateProgress();
      if (drawerOpen && currentCode) updateDrawerAprob(currentCode);
    }
    function updateProgress() {
      const nA = aprobadas.size;
      const crA = CURSOS.filter((c) => aprobadas.has(c.codigo)).reduce((a, c) => a + (c.creditos || 0), 0);
      const pct = conCreditos ? (totCr ? Math.round((crA / totCr) * 100) : 0) : Math.round((nA / CURSOS.length) * 100);
      $("prog-aprob").textContent = nA;
      $("prog-aprob-l").textContent = `/ ${CURSOS.length} asignaturas`;
      $("prog-cred").textContent = crA;
      $("prog-fill").style.width = pct + "%";
      $("prog-pct").textContent = pct + "%";
      $("prog-bar").setAttribute("aria-valuenow", String(pct));
    }
    function updateDrawerAprob(code) {
      const btn = $("dw-aprob");
      const done = aprobadas.has(code);
      btn.classList.toggle("is-done", done);
      btn.textContent = done ? "✓ Aprobada — quitar" : "Marcar como aprobada";
      btn.onclick = () => toggleAprobada(code);
      // Coherencia: avisar si está aprobada pero le falta algún prerrequisito
      // (puede ser legítimo, p. ej. una convalidación, pero conviene revisarlo).
      const faltan = done ? PRE[code].filter((p) => !aprobadas.has(p)) : [];
      const nota = $("dw-nota");
      nota.hidden = !faltan.length;
      nota.textContent = faltan.length
        ? `Marcaste esta asignatura como aprobada, pero falta${faltan.length > 1 ? "n" : ""} ${faltan.map((p) => byCode[p].nombre).join(", ")}. Si la convalidaste, ignora este aviso.`
        : "";
    }
    $("prog-reset").onclick = () => {
      if (!aprobadas.size) return;
      if (confirm("¿Desmarcar todas las asignaturas aprobadas?")) { aprobadas.clear(); saveAprob(); refreshStates(); }
    };
    refreshStates();
    cargarAvance();
    document.body.classList.remove("cargando");
    $("board").removeAttribute("aria-busy");
  }

  iniciar();
})();
