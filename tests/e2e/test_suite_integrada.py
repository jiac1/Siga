"""Suite integrada: cambiar de app desde la barra común y retomar el trabajo desde el portal."""

from conftest import abrir
from test_accesibilidad import _auditar

ESTADO_MALLA = "/core/api/v1/espacio/estado/malla/civil-informatica"


def _boton_apps(pagina):
    boton = pagina.locator("button.siga-apps-btn")
    boton.wait_for()
    return boton


def test_selector_de_aplicaciones_en_apps_estaticas_y_django(pagina, suite_url):
    abrir(pagina, f"{suite_url}/apps/horarios/index.html")
    boton = _boton_apps(pagina)
    assert boton.get_attribute("aria-expanded") == "false"

    # Con teclado: Enter abre y enfoca la app actual; las flechas recorren; Escape vuelve al botón
    boton.focus()
    pagina.keyboard.press("Enter")
    panel = pagina.locator(".siga-apps-panel")
    panel.wait_for()
    pagina.wait_for_function("() => document.querySelectorAll('.siga-apps-grid a[href]').length >= 5")
    actual = pagina.locator('.siga-apps-grid a[aria-current="page"]')
    assert actual.count() == 1 and "Generador de horarios" in actual.inner_text()
    assert pagina.evaluate("document.activeElement.getAttribute('aria-current')") == "page"
    pagina.keyboard.press("ArrowRight")
    assert pagina.evaluate("document.activeElement.getAttribute('aria-current')") is None
    _auditar(pagina)
    pagina.keyboard.press("Escape")
    assert panel.is_hidden() and boton.get_attribute("aria-expanded") == "false"
    assert pagina.evaluate("document.activeElement.classList.contains('siga-apps-btn')")

    # Con mouse: saltar directo a una app Django, que trae el mismo selector
    boton.click()
    pagina.get_by_role("link", name="Estrés de malla").click()
    pagina.wait_for_url("**/estres-malla/**")
    _boton_apps(pagina).click()
    actual = pagina.locator('.siga-apps-grid a[aria-current="page"]')
    actual.wait_for()
    assert "Estrés de malla" in actual.inner_text()

    # Y volver a una app estática
    pagina.get_by_role("link", name="Malla curricular").click()
    pagina.wait_for_url("**/apps/malla/**")
    _boton_apps(pagina)


def test_portal_muestra_el_trabajo_reciente(pagina, suite_url):
    url = suite_url + ESTADO_MALLA
    r = pagina.request.put(url, data={"titulo": "Ing. Civil en Informática", "datos": {"aprobadas": []}})
    assert r.ok, r.text()
    try:
        abrir(pagina, f"{suite_url}/index.html")
        bloque = pagina.locator("#bloque-recientes")
        bloque.wait_for()
        enlace = bloque.get_by_role("link", name="Ing. Civil en Informática")
        assert enlace.get_attribute("href") == "apps/malla/ver.html?c=civil-informatica"
        assert "Malla curricular · recién" in enlace.inner_text()
        _auditar(pagina)
        enlace.click()
        pagina.wait_for_url("**/apps/malla/ver.html?c=civil-informatica")
    finally:
        pagina.request.delete(url)
