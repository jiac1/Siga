/* SIGA-DSS — selector de aplicaciones de la suite (cambiar de app sin volver al portal).

   Convierte el enlace «Aplicaciones» de la barra común en un botón que despliega las
   aplicaciones habilitadas para la cuenta, con la actual marcada. Sirve para las dos
   barras: la de las apps estáticas (suite-bar.js) y la de los módulos Django
   (suite_sso/barra.html). Si este script no carga, el enlace sigue llevando al portal.

   Marcado esperado:  <a href="/index.html" data-siga-apps>Aplicaciones</a>

   API:
     SigaApps.catalogo        catálogo local (nombre, ruta, ícono, grupo) de cada módulo
     SigaApps.icono(slug)     SVG del ícono del módulo (string)
     SigaApps.rutaDe(m, modo) URL del módulo según el modo (suite / independiente)
     SigaApps.disponibles()   Promise<[módulo]> habilitados para la cuenta
     SigaApps.mejorar(raiz)   activa el selector en los [data-siga-apps] dentro de raiz  */
(function () {
  if (window.SigaApps) { window.SigaApps.mejorar(document); return; }

  const CFG = window.SUITE_CONFIG || {
    coreApi: "/core/api/v1",
    modulos: { "mapa-calor": { suite: "/mapa-calor/" }, "estres-malla": { suite: "/estres-malla/" } },
  };

  const CATALOGO = [
    { slug: "malla", nombre: "Malla curricular", ruta: "/apps/malla/index.html", grupo: "estudiantes",
      descripcion: "Consulta interactiva de la malla de tu carrera, con prerrequisitos y registro de avance." },
    { slug: "horarios", nombre: "Generador de horarios", ruta: "/apps/horarios/index.html", grupo: "estudiantes",
      descripcion: "Combinaciones de horario sin topes a partir de la programación académica." },
    { slug: "convalidacion", nombre: "Convalidación de asignaturas", ruta: "/apps/convalidacion/index.html", grupo: "postulantes",
      publico: true, descripcion: "Pre-evaluación de convalidación para postulantes de otras universidades." },
    { slug: "mapa-calor", nombre: "Mapa de calor de salas", ruta: "/mapa-calor/", grupo: "gestion",
      descripcion: "Ocupación de salas por bloque horario a partir de la programación académica." },
    { slug: "estres-malla", nombre: "Estrés de malla", ruta: "/estres-malla/", grupo: "gestion",
      descripcion: "Cuellos de botella de la malla según tasas de reprobación." },
  ];

  const ICONOS = {
    "malla": '<path d="M4 5h6v5H4zM14 5h6v5h-6zM9 14h6v5H9zM7 10v2h10v-2M12 12v2"/>',
    "horarios": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4M8 14h3M13 14h3M8 17h3"/>',
    "convalidacion": '<path d="M7 7h11l-3-3M17 17H6l3 3"/><path d="M4 7v4M20 13v4"/>',
    "mapa-calor": '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 9.3h16M4 14.6h16M9.3 4v16M14.6 4v16"/>',
    "estres-malla": '<path d="M4 19h16M6 16l4-5 3 3 5-7"/><circle cx="18" cy="7" r="1.4"/>',
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function icono(slug) {
    const d = ICONOS[slug];
    return d ? `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>` : "";
  }
  function modoActual() {
    if (!window.SuiteAuth || !window.SuiteAuth.ready) return Promise.resolve("suite");
    return window.SuiteAuth.ready.then((r) => r.modo).catch(() => "suite");
  }
  function rutaDe(m, modo) {
    const ext = (CFG.modulos || {})[m.slug];
    if (ext) return modo === "suite" ? ext.suite : (ext.independiente || ext.suite);
    const local = CATALOGO.find((c) => c.slug === m.slug);
    return m.ruta || (local && local.ruta) || "/";
  }

  let cache = null;
  function disponibles() {
    if (cache) return cache;
    cache = modoActual().then(async (modo) => {
      let lista = null;
      if (modo === "suite") {
        try {
          const r = await fetch(CFG.coreApi + "/modulos", { credentials: "include", headers: { Accept: "application/json" } });
          if (r.ok) lista = (await r.json()).filter((m) => m.habilitado || m.acceso_publico);
        } catch (e) { /* sin core: catálogo local */ }
      }
      lista = lista || CATALOGO;
      return lista.map((m) => {
        const local = CATALOGO.find((c) => c.slug === m.slug) || {};
        return { ...local, ...m, nombre: m.nombre || local.nombre, href: rutaDe(m, modo) };
      });
    });
    return cache;
  }

  function esActual(href) {
    try {
      const u = new URL(href, location.href);
      if (u.origin !== location.origin) return false;
      const dir = u.pathname.replace(/[^/]*$/, "");  // /apps/malla/index.html -> /apps/malla/
      return dir !== "/" && location.pathname.startsWith(dir);
    } catch (e) { return false; }
  }

  const CSS = `
  .siga-apps{position:relative;display:inline-flex}
  .siga-apps-panel{position:absolute;right:0;top:calc(100% + 8px);z-index:1100;width:min(340px,calc(100vw - 24px));
    background:#fff;border:1px solid var(--siga-line,#E2E2DC);border-radius:14px;padding:10px;
    box-shadow:0 18px 40px -12px rgba(16,24,20,.28);font-family:var(--siga-font,"Segoe UI",system-ui,sans-serif)}
  .siga-apps-panel[hidden]{display:none}
  .siga-apps-panel h2{margin:4px 6px 8px;font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--siga-ink-2,#5B5E56)}
  .siga-apps-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;list-style:none;margin:0;padding:0}
  .siga-apps-grid a{display:flex;flex-direction:column;align-items:center;gap:7px;padding:12px 6px;border-radius:10px;
    text-align:center;font-size:12px;font-weight:600;line-height:1.25;color:var(--siga-ink,#191B16);text-decoration:none}
  .siga-apps-grid a:hover,.siga-apps-grid a:focus-visible{background:var(--siga-brand-soft,#E7F1EC);outline:none}
  .siga-apps-grid a:focus-visible{box-shadow:0 0 0 2px var(--siga-brand,#1D6B55)}
  .siga-apps-grid a[aria-current="page"]{background:var(--siga-brand-soft,#E7F1EC);color:var(--siga-brand-strong,#155443)}
  .siga-apps-ico{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;background:var(--siga-brand,#1D6B55);color:#fff}
  .siga-apps-ico svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .siga-apps-pie{display:block;margin:8px 6px 2px;padding-top:8px;border-top:1px solid var(--siga-line,#E2E2DC);
    font-size:12.5px;font-weight:600;color:var(--siga-brand-strong,#155443)}
  .siga-apps-btn .siga-apps-dots{display:inline-grid;grid-template-columns:repeat(3,3px);gap:2px;margin-right:7px;vertical-align:middle}
  .siga-apps-btn .siga-apps-dots i{width:3px;height:3px;border-radius:1px;background:currentColor}
  .siga-apps-btn{cursor:pointer;font-family:inherit}
  @media (max-width:640px){
    .siga-apps-panel{position:fixed;left:12px;right:12px;top:calc(var(--siga-bar-height,56px) + 6px);width:auto}}
  @media (max-width:480px){.siga-apps-grid{grid-template-columns:repeat(2,1fr)}}`;

  function asegurarCss() {
    if (document.getElementById("siga-apps-css")) return;
    const st = document.createElement("style");
    st.id = "siga-apps-css";
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  let n = 0;
  function mejorarUno(enlace) {
    if (enlace.dataset.sigaAppsListo) return;
    enlace.dataset.sigaAppsListo = "1";
    asegurarCss();
    const id = "siga-apps-panel-" + (++n);
    const portal = enlace.getAttribute("href") || "/";

    const caja = document.createElement("span");
    caja.className = "siga-apps";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = enlace.className + " siga-apps-btn";
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", id);
    btn.innerHTML = '<span class="siga-apps-dots" aria-hidden="true">' + "<i></i>".repeat(9) + "</span>";
    btn.appendChild(document.createTextNode(enlace.textContent.trim() || "Aplicaciones"));
    const panel = document.createElement("div");
    panel.className = "siga-apps-panel";
    panel.id = id;
    panel.hidden = true;
    panel.innerHTML = `<h2 id="${id}-t">Cambiar de aplicación</h2>
      <ul class="siga-apps-grid" aria-labelledby="${id}-t"><li><a href="${esc(portal)}">Cargando…</a></li></ul>
      <a class="siga-apps-pie" href="${esc(portal)}">Ver todas en el portal →</a>`;
    caja.append(btn, panel);
    enlace.replaceWith(caja);

    disponibles().then((apps) => {
      panel.querySelector(".siga-apps-grid").innerHTML = apps.map((m) => {
        const actual = esActual(m.href);
        return `<li><a href="${esc(m.href)}"${actual ? ' aria-current="page"' : ""}>` +
          `<span class="siga-apps-ico" aria-hidden="true">${icono(m.slug)}</span>${esc(m.nombre)}</a></li>`;
      }).join("");
    });

    const enlaces = () => [...panel.querySelectorAll("a")];
    function abrir(enfocar) {
      panel.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      if (enfocar) (panel.querySelector('a[aria-current="page"]') || enlaces()[0]).focus();
    }
    function cerrar(devolverFoco) {
      if (panel.hidden) return;
      panel.hidden = true;
      btn.setAttribute("aria-expanded", "false");
      if (devolverFoco) btn.focus();
    }
    btn.addEventListener("click", (e) => {
      if (panel.hidden) abrir(e.detail === 0); else cerrar(false);  // detail 0: activado con teclado
    });
    btn.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); abrir(true); }
    });
    panel.addEventListener("keydown", (e) => {
      const lista = enlaces();
      const i = lista.indexOf(document.activeElement);
      const mover = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (e.key === "Escape") { e.preventDefault(); cerrar(true); }
      else if (mover) { e.preventDefault(); lista[(i + mover + lista.length) % lista.length].focus(); }
      else if (e.key === "Home") { e.preventDefault(); lista[0].focus(); }
      else if (e.key === "End") { e.preventDefault(); lista[lista.length - 1].focus(); }
    });
    document.addEventListener("click", (e) => { if (!caja.contains(e.target)) cerrar(false); });
    caja.addEventListener("focusout", (e) => { if (e.relatedTarget && !caja.contains(e.relatedTarget)) cerrar(false); });
  }

  function mejorar(raiz) {
    (raiz || document).querySelectorAll("a[data-siga-apps]").forEach(mejorarUno);
  }

  window.SigaApps = { catalogo: CATALOGO, icono, rutaDe, disponibles, mejorar };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => mejorar(document));
  else mejorar(document);
})();
