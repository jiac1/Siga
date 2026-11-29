"""Diseño móvil: cada página cabe en un teléfono (375 px) sin desplazamiento horizontal.

El desborde horizontal es el síntoma más común de un layout roto en móvil
(tablas o grillas de ancho fijo, textos largos sin cortar, márgenes negativos).
Las regiones que se desplazan a propósito (la malla, el calendario) lo hacen
dentro de su propio contenedor y no cuentan como desborde de la página.
"""

import pytest
from conftest import abrir
from paginas import PUBLICAS, SITIO, SUITE

TELEFONO = {"width": 375, "height": 740}

DESBORDE_JS = """() => {
  const doc = document.documentElement;
  // Elementos visibles que sobresalen del viewport por la derecha (los 3 primeros, para el mensaje).
  const culpables = [...document.querySelectorAll('body *')].filter(el => {
    const r = el.getBoundingClientRect();
    if (!r.width || getComputedStyle(el).position === 'fixed') return false;
    let p = el.parentElement;
    while (p && p !== document.body) {
      const ox = getComputedStyle(p).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') return false;
      p = p.parentElement;
    }
    return r.right > doc.clientWidth + 1;
  }).slice(0, 3).map(el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
                           (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''));
  return {exceso: doc.scrollWidth - doc.clientWidth, culpables};
}"""


def _sin_desborde(p):
    r = p.evaluate(DESBORDE_JS)
    assert r["exceso"] <= 1, f"{p.url} desborda {r['exceso']}px en horizontal; revisar: {r['culpables']}"


@pytest.fixture
def telefono(browser, estado_sesion):
    contexto = browser.new_context(
        storage_state=estado_sesion, viewport=TELEFONO, is_mobile=True, has_touch=True, device_scale_factor=2
    )
    p = contexto.new_page()
    yield p
    contexto.close()


@pytest.mark.parametrize("ruta", {**SUITE, **PUBLICAS}.values(), ids={**SUITE, **PUBLICAS}.keys())
def test_suite_cabe_en_un_telefono(telefono, suite_url, ruta):
    abrir(telefono, suite_url + ruta)
    assert telefono.locator('meta[name="viewport"]').count() == 1, "Falta <meta name=viewport>"
    _sin_desborde(telefono)


@pytest.mark.parametrize("ruta", SITIO.values(), ids=SITIO.keys())
def test_sitio_siga_cabe_en_un_telefono(telefono, sitio_url, ruta):
    abrir(telefono, sitio_url + ruta)
    _sin_desborde(telefono)


CON_BARRA = [SUITE["malla-portada"], SUITE["horarios"], SUITE["mapa-calor"], SUITE["estres-malla"]]


@pytest.mark.parametrize("ruta", CON_BARRA)
def test_barra_de_la_suite_visible_en_movil(telefono, suite_url, ruta):
    """La barra común sigue arriba y su selector «Aplicaciones» es alcanzable con el dedo (≥ 24 px)."""
    abrir(telefono, suite_url + ruta)
    barra = telefono.locator("#suite-bar")
    assert barra.is_visible()
    caja = barra.get_by_role("button", name="Aplicaciones", exact=True).bounding_box()
    assert caja and caja["height"] >= 24 and caja["x"] + caja["width"] <= TELEFONO["width"]
