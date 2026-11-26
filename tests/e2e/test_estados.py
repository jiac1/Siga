"""Estados de carga, vacío y error: la interfaz siempre explica qué pasa.

Se simulan fallas reales interceptando la red con Playwright (un servicio caído,
un enlace roto, un archivo equivocado) y se verifica que el usuario reciba un
mensaje comprensible en lugar de una pantalla en blanco o un error de consola.
"""

import re

import pytest
from conftest import abrir
from paginas import SITIO, SUITE


@pytest.mark.parametrize("ruta", SUITE.values(), ids=SUITE.keys())
def test_paginas_sin_errores_de_javascript_ni_recursos_rotos(pagina, suite_url, ruta):
    errores, rotos = [], []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    pagina.on("console", lambda m: m.type == "error" and errores.append(m.text))
    pagina.on("response", lambda r: r.status >= 400 and rotos.append(f"{r.status} {r.url}"))
    abrir(pagina, suite_url + ruta)
    assert not rotos, f"Recursos con error en {ruta}: {rotos}"
    assert not errores, f"Errores de JavaScript en {ruta}: {errores}"


def test_sin_llamadas_a_servicios_de_terceros(pagina, suite_url):
    """Las apps no envían datos de uso a contadores externos (solo fuentes tipográficas y CDN de librerías)."""
    permitidos = re.compile(
        r"^(https?://(localhost|127\.0\.0\.1)|https://fonts\.(googleapis|gstatic)\.com|https://cdn\.jsdelivr\.net)"
    )
    externos = []
    pagina.on("request", lambda r: r.url.startswith("http") and not permitidos.match(r.url) and externos.append(r.url))
    for ruta in SUITE.values():
        abrir(pagina, suite_url + ruta)
    assert not externos, f"Llamadas a terceros no esperadas: {sorted(set(externos))}"


def test_sin_sesion_redirige_al_ingreso(pagina_anonima, suite_url):
    abrir(pagina_anonima, suite_url + SUITE["malla-portada"])
    pagina_anonima.wait_for_url(re.compile(r"/core/ingresar/\?next="))
    assert "apps%2Fmalla" in pagina_anonima.url


def test_ingreso_con_clave_incorrecta_muestra_alerta(pagina_anonima, suite_url, credenciales):
    abrir(pagina_anonima, suite_url + "/core/ingresar/")
    pagina_anonima.get_by_label("Correo").fill(credenciales[0])
    pagina_anonima.get_by_label("Contraseña").fill("clave-incorrecta-e2e")
    pagina_anonima.get_by_role("button", name="Ingresar").click()
    alerta = pagina_anonima.get_by_role("alert")
    assert alerta.is_visible() and alerta.inner_text().strip()


def test_malla_inexistente_muestra_error_y_salida(pagina, suite_url):
    abrir(pagina, suite_url + "/apps/malla/ver.html?c=carrera-que-no-existe")
    alerta = pagina.get_by_role("alert")
    alerta.wait_for()
    assert "No encontramos esa malla" in alerta.inner_text()
    assert alerta.get_by_role("link", name="Ver todas las carreras").is_visible()
    assert "cargando" not in (pagina.locator("body").get_attribute("class") or "")


def test_malla_mientras_carga_avisa_ocupado(pagina, suite_url):
    """Mientras llegan los datos el tablero está marcado aria-busy; al terminar, ya no."""
    retenidas = []
    pagina.route("**/apps/malla/datos/*.json", lambda route: retenidas.append(route))  # retiene la respuesta de datos
    pagina.goto(suite_url + SUITE["malla-carrera"], wait_until="domcontentloaded")
    pagina.wait_for_function("() => true")
    assert pagina.locator("#board").get_attribute("aria-busy") == "true"
    assert "cargando" in pagina.locator("body").get_attribute("class")
    assert pagina.get_by_role("heading", level=1).inner_text() == "Cargando malla…"
    while not retenidas:
        pagina.wait_for_timeout(50)
    retenidas[0].continue_()
    pagina.wait_for_function("() => !document.getElementById('board').hasAttribute('aria-busy')")
    assert pagina.locator("#board button").count() > 10


def test_portal_avisa_si_no_puede_consultar_los_modulos(pagina, suite_url):
    pagina.route("**/core/api/v1/modulos", lambda route: route.fulfill(status=503, body="no disponible"))
    abrir(pagina, suite_url + SUITE["portal"])
    aviso = pagina.locator("#aviso")
    aviso.wait_for()
    assert "No pudimos consultar" in aviso.inner_text()
    assert pagina.locator("#secciones .card").count() > 0, "Sin catálogo, igual debe mostrar las aplicaciones"


def test_mapa_de_calor_rechaza_archivos_que_no_son_xlsx(pagina, suite_url):
    abrir(pagina, suite_url + SUITE["mapa-calor"])
    pagina.locator("#file-input").set_input_files(
        files=[{"name": "programacion.csv", "mimeType": "text/csv", "buffer": b"a;b;c\n1;2;3\n"}]
    )
    error = pagina.locator("#drop-error")
    assert "no es un archivo .xlsx" in error.inner_text()
    assert pagina.get_by_role("button", name="Generar mapa de calor").is_disabled()


def test_mapa_de_calor_informa_si_el_excel_no_sirve(pagina, suite_url):
    """Un .xlsx sin las columnas esperadas vuelve con un mensaje de error del servidor, no con un 500."""
    abrir(pagina, suite_url + SUITE["mapa-calor"])
    pagina.locator("#file-input").set_input_files(
        files=[
            {
                "name": "vacio.xlsx",
                "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "buffer": b"esto no es un libro de Excel",
            }
        ]
    )
    boton = pagina.get_by_role("button", name="Generar mapa de calor")
    with pagina.expect_navigation():
        boton.click()
    assert pagina.get_by_role("alert").is_visible()


@pytest.mark.parametrize("ruta", SITIO.values(), ids=SITIO.keys())
def test_sitio_siga_sin_errores_de_javascript(pagina_anonima, sitio_url, ruta):
    errores = []
    pagina_anonima.on("pageerror", lambda e: errores.append(str(e)))
    abrir(pagina_anonima, sitio_url + ruta)
    assert not errores, f"Errores de JavaScript en {ruta}: {errores}"
