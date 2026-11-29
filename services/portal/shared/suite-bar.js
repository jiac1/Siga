/* SIGA-DSS — barra superior compartida, inyectada sin tocar el HTML/CSS/JS
   propio de cada app. Requiere antes:
     <script>window.SUITE_APP_DEPTH = 2;</script>      // niveles bajo la raíz
     <link rel="stylesheet" href="RUTA/tokens.css">
     <link rel="stylesheet" href="RUTA/suite-bar.css">
     <script src="RUTA/suite-config.js"></script>
     <script src="RUTA/auth.js"></script>
   y luego:
     <script src="RUTA/suite-bar.js" data-app="Malla curricular"></script>

   Además: agrega el favicon de la suite si la página no tiene uno y aplica
   el tema común (tema-apps.css) que adapta los colores propios de cada app. */
(function () {
  const thisScript = document.currentScript;
  const appName = thisScript.getAttribute("data-app") || "SIGA-DSS";
  const root = "../".repeat(window.SUITE_APP_DEPTH || 0);

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  function iniciales(nombre) {
    const partes = String(nombre || "").trim().split(/\s+/).filter(Boolean);
    return ((partes[0] || "?")[0] + (partes.length > 1 ? partes[partes.length - 1][0] : "")).toUpperCase();
  }

  function asegurarHead() {
    const head = document.head;
    if (!head.querySelector('link[rel~="icon"]')) {
      const icono = document.createElement("link");
      icono.rel = "icon";
      icono.type = "image/svg+xml";
      icono.href = root + "shared/favicon.svg";
      head.appendChild(icono);
    }
    if (!head.querySelector('link[data-siga-tema]')) {
      const tema = document.createElement("link");
      tema.rel = "stylesheet";
      tema.href = root + "shared/tema-apps.css";
      tema.setAttribute("data-siga-tema", "");
      head.appendChild(tema); // al final: gana sobre los estilos propios de la app
    }
  }

  /* Compensa el padding de <body> para que la barra ocupe todo el ancho y
     quede pegada arriba, sin importar cómo maquetó cada app su página. */
  function ajustarAncho(bar) {
    const cs = getComputedStyle(document.body);
    const top = parseFloat(cs.paddingTop) || 0;
    const izq = parseFloat(cs.paddingLeft) || 0;
    const der = parseFloat(cs.paddingRight) || 0;
    bar.style.marginTop = top ? `-${top}px` : "";
    bar.style.marginLeft = izq ? `-${izq}px` : "";
    bar.style.marginRight = der ? `-${der}px` : "";
    bar.style.marginBottom = top ? `${top}px` : "";
    if (cs.display === "flex" && cs.flexDirection.startsWith("row")) bar.style.width = "100%";
  }

  function pintar(usuario) {
    let bar = document.getElementById("suite-bar");
    if (!bar) {
      // <div> y no <header>: las apps traen estilos propios para `header` que no deben aplicarse a la barra.
      bar = document.createElement("div");
      bar.id = "suite-bar";
      bar.setAttribute("role", "banner");
      document.body.insertBefore(bar, document.body.firstChild);
    }
    const quien = usuario
      ? `<span class="suite-bar-user" title="${esc(usuario.organizacion || "")}">` +
        `<span class="suite-bar-avatar" aria-hidden="true">${esc(iniciales(usuario.nombre))}</span>` +
        `<span class="nombre">${esc(usuario.nombre)}</span></span>`
      : "";
    const salir = usuario ? `<a class="suite-bar-link" href="#" id="suite-bar-logout">Salir</a>` : "";
    bar.innerHTML = `
      <div class="suite-bar-left">
        <a class="suite-bar-brand" href="${root}index.html">
          <span class="suite-bar-mark" aria-hidden="true">S</span>
          <span><b>SIGA-DSS</b><small>Gestión académica</small></span>
        </a>
        <span class="suite-bar-sep" aria-hidden="true">/</span>
        <span class="suite-bar-app">${esc(appName)}</span>
      </div>
      <nav class="suite-bar-right" aria-label="Suite">
        ${quien}
        <a class="suite-bar-link" href="${root}index.html" data-siga-apps>Aplicaciones</a>
        ${salir}
      </nav>`;
    ajustarAncho(bar);
    activarSelector(bar);
    const logout = bar.querySelector("#suite-bar-logout");
    if (logout) {
      logout.addEventListener("click", (e) => {
        e.preventDefault();
        if (window.SuiteAuth) window.SuiteAuth.logout();
      });
    }
  }

  /* Selector de aplicaciones (shared/selector-apps.js): se carga una vez y se vuelve a
     aplicar cada vez que la barra se repinta (p.ej. al confirmar la sesión). */
  function activarSelector(bar) {
    if (window.SigaApps) { window.SigaApps.mejorar(bar); return; }
    if (document.getElementById("siga-apps-js")) return;  // ya viene en camino: se aplica al cargar
    const s = document.createElement("script");
    s.id = "siga-apps-js";
    s.src = root + "shared/selector-apps.js";
    document.head.appendChild(s);
  }

  /* Enlace "Saltar al contenido" (primer elemento enfocable de la página):
     apunta al <main> de la app; si la app no tiene <main>, no se agrega. */
  function enlaceSalto() {
    if (document.querySelector(".siga-skip")) return;
    const destino = document.getElementById("contenido") || document.querySelector("main");
    if (!destino) return;
    if (!destino.id) destino.id = "contenido";
    const a = document.createElement("a");
    a.className = "siga-skip";
    a.href = "#" + destino.id;
    a.textContent = "Saltar al contenido";
    document.body.insertBefore(a, document.body.firstChild);
  }

  asegurarHead();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", enlaceSalto);
  else enlaceSalto();
  const auth = window.SuiteAuth;
  pintar(auth ? auth.getUser() : null);
  if (auth && auth.ready) auth.ready.then(({ usuario }) => pintar(usuario));
})();
