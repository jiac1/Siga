/* SIGA-DSS — espacio de trabajo compartido (front-end).

   Guarda el estado que cada app debe conservar entre sesiones y equipos.
   Con la Suite completa vive en la cuenta del usuario (API core
   /espacio/estado/<modulo>/<clave>); sin ella, en este navegador. Siempre se
   deja además una copia local, para pintar al instante y no perder cambios
   si la red falla.

   Requiere antes suite-config.js y auth.js.

   API:
     SigaEspacio.leer(modulo, clave)                 -> Promise<{datos, origen} | null>
     SigaEspacio.guardar(modulo, clave, datos, opc)  -> Promise<"cuenta" | "local" | "error">
         opc.titulo   nombre legible (aparece en «Trabajo reciente» del portal)
         opc.demora   ms de espera para agrupar cambios seguidos (por defecto 600)
     SigaEspacio.listar(modulo)                      -> Promise<[{clave, titulo, actualizado}]>
     SigaEspacio.alCambiarEstado(fn)                 fn("guardando" | "cuenta" | "local" | "error")   */
(function () {
  const CFG = window.SUITE_CONFIG || { coreApi: "/core/api/v1" };
  const oyentes = [];
  const pendientes = {};

  function avisar(estado) { oyentes.forEach((fn) => { try { fn(estado); } catch (e) { /* oyente roto */ } }); }

  let ctx = null;  // se resuelve una vez; lo usa también el envío de emergencia al cerrar la pestaña
  async function contexto() {
    if (ctx) return ctx;
    const r = window.SuiteAuth ? await window.SuiteAuth.ready : { modo: "standalone", usuario: null };
    const u = r.usuario || {};
    ctx = { enCuenta: r.modo === "suite" && !!r.usuario, dueno: u.email || u.nombre || "anonimo" };
    return ctx;
  }
  contexto();

  function claveLocal(dueno, modulo, clave) { return `siga-espacio:${dueno}:${modulo}:${clave}`; }
  function leerLocal(k) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : null; } catch (e) { return null; } }
  function escribirLocal(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } }

  function url(modulo, clave) {
    return `${CFG.coreApi}/espacio/estado/${encodeURIComponent(modulo)}` + (clave ? `/${encodeURIComponent(clave)}` : "");
  }

  async function leer(modulo, clave) {
    const { enCuenta, dueno } = await contexto();
    const local = leerLocal(claveLocal(dueno, modulo, clave));
    if (enCuenta) {
      try {
        const r = await fetch(url(modulo, clave), { credentials: "include", headers: { Accept: "application/json" }, cache: "no-store" });
        if (r.ok) {
          const e = await r.json();
          if (e.datos == null) return local ? { datos: local.datos, origen: "local" } : null;
          escribirLocal(claveLocal(dueno, modulo, clave), { datos: e.datos, ts: Date.parse(e.actualizado) || Date.now() });
          return { datos: e.datos, origen: "cuenta" };
        }
      } catch (e) { /* sin red: se usa la copia local */ }
    }
    return local ? { datos: local.datos, origen: "local" } : null;
  }

  async function enviar(modulo, clave, datos, titulo, keepalive) {
    const { enCuenta, dueno } = await contexto();
    const okLocal = escribirLocal(claveLocal(dueno, modulo, clave), { datos, ts: Date.now() });
    if (!enCuenta) return okLocal ? "local" : "error";
    try {
      const r = await fetch(url(modulo, clave), {
        method: "PUT", credentials: "include", keepalive: !!keepalive,
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ datos, titulo: titulo || "" }),
      });
      return r.ok ? "cuenta" : (okLocal ? "local" : "error");
    } catch (e) {
      return okLocal ? "local" : "error";
    }
  }

  function guardar(modulo, clave, datos, opc) {
    const o = opc || {};
    const id = modulo + "/" + clave;
    avisar("guardando");
    if (ctx) escribirLocal(claveLocal(ctx.dueno, modulo, clave), { datos, ts: Date.now() });  // nunca se pierde
    if (pendientes[id]) clearTimeout(pendientes[id].t);
    return new Promise((resolver) => {
      const anteriores = pendientes[id] ? pendientes[id].resolvers : [];
      const resolvers = anteriores.concat(resolver);
      pendientes[id] = {
        modulo, clave, datos, titulo: o.titulo, resolvers,
        t: setTimeout(async () => {
          delete pendientes[id];
          const res = await enviar(modulo, clave, datos, o.titulo);
          avisar(res);
          resolvers.forEach((r) => r(res));
        }, o.demora == null ? 600 : o.demora),
      };
    });
  }

  async function listar(modulo) {
    const { enCuenta } = await contexto();
    if (!enCuenta) return [];
    try {
      const r = await fetch(url(modulo), { credentials: "include", headers: { Accept: "application/json" }, cache: "no-store" });
      return r.ok ? await r.json() : [];
    } catch (e) { return []; }
  }

  // Si el usuario cierra o cambia de página con cambios pendientes, se envían de inmediato
  // (keepalive deja que la petición termine aunque la página ya no exista).
  window.addEventListener("pagehide", () => {
    Object.keys(pendientes).forEach((id) => {
      const p = pendientes[id];
      clearTimeout(p.t);
      delete pendientes[id];
      enviar(p.modulo, p.clave, p.datos, p.titulo, true);
    });
  });

  window.SigaEspacio = { leer, guardar, listar, alCambiarEstado: (fn) => oyentes.push(fn) };
})();
