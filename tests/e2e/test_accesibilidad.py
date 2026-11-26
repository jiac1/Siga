"""Accesibilidad automática (WCAG 2.1 A/AA) con axe-core sobre cada página.

Falla ante cualquier infracción de impacto «serious» o «critical»: contraste
insuficiente, controles sin nombre, ARIA inválido, foco atrapado en contenido
oculto, etc. Las de impacto menor se informan en el mensaje pero no bloquean.
"""

import pytest
from axe_playwright_python.sync_playwright import Axe
from conftest import abrir
from paginas import PUBLICAS, SITIO, SUITE

axe = Axe()
BLOQUEANTES = {"serious", "critical"}


def _auditar(p):
    res = axe.run(p, options={"runOnly": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]})
    graves = [v for v in res.response["violations"] if v["impact"] in BLOQUEANTES]
    detalle = "\n".join(
        f"- {v['id']} ({v['impact']}, {len(v['nodes'])} nodos): {v['help']}\n    "
        + "\n    ".join(f"{n['target']} {n['html'][:120]}" for n in v["nodes"][:4])
        for v in graves
    )
    assert not graves, f"Infracciones de accesibilidad en {p.url}:\n{detalle}"


@pytest.mark.parametrize("ruta", SUITE.values(), ids=SUITE.keys())
def test_suite_sin_infracciones_graves(pagina, suite_url, ruta):
    abrir(pagina, suite_url + ruta)
    _auditar(pagina)


@pytest.mark.parametrize("ruta", PUBLICAS.values(), ids=PUBLICAS.keys())
def test_paginas_publicas_sin_infracciones_graves(pagina_anonima, suite_url, ruta):
    abrir(pagina_anonima, suite_url + ruta)
    _auditar(pagina_anonima)


@pytest.mark.parametrize("ruta", SITIO.values(), ids=SITIO.keys())
def test_sitio_siga_sin_infracciones_graves(pagina_anonima, sitio_url, ruta):
    abrir(pagina_anonima, sitio_url + ruta)
    _auditar(pagina_anonima)


@pytest.mark.parametrize("ruta", [SUITE["malla-carrera"], SUITE["horarios"], SUITE["mapa-calor"]])
def test_enlace_saltar_al_contenido(pagina, suite_url, ruta):
    """El primer Tab muestra «Saltar al contenido» y lleva al <main> de la app."""
    abrir(pagina, suite_url + ruta)
    pagina.keyboard.press("Tab")
    salto = pagina.locator(".siga-skip")
    assert salto.evaluate("el => el === document.activeElement"), "El primer elemento enfocable no es el salto"
    assert salto.is_visible()
    destino = salto.get_attribute("href")
    assert pagina.locator(f"main{destino}").count() == 1


def test_panel_de_asignatura_es_modal(pagina, suite_url):
    """El detalle de una asignatura atrapa el foco, cierra con Escape y lo devuelve a la tarjeta."""
    abrir(pagina, suite_url + SUITE["malla-carrera"])
    tarjeta = pagina.locator("#board button").first
    tarjeta.focus()
    pagina.keyboard.press("Enter")
    panel = pagina.locator("#drawer")
    pagina.wait_for_function("() => !document.getElementById('drawer').inert")
    assert panel.get_attribute("aria-hidden") == "false"
    for _ in range(12):  # recorrer más elementos de los que tiene el panel
        pagina.keyboard.press("Tab")
        assert panel.evaluate("el => el.contains(document.activeElement)"), "El foco salió del panel modal"
    pagina.keyboard.press("Escape")
    assert panel.get_attribute("aria-hidden") == "true"
    assert tarjeta.evaluate("el => el === document.activeElement"), "El foco no volvió a la asignatura"
