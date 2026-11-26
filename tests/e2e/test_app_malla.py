"""Malla curricular: consulta interactiva, prerrequisitos y registro de avance en la cuenta."""

import json
import re

import pytest
from conftest import RAIZ, abrir

INDICE = json.loads((RAIZ / "services/portal/shared/mallas/index.json").read_text(encoding="utf-8"))
DATOS = RAIZ / "services/portal/apps/malla/datos"
CARRERA = "civil-informatica"


def cursos(slug):
    return json.loads((DATOS / f"{slug}.json").read_text(encoding="utf-8"))["cursos"]


@pytest.fixture
def malla(pagina, suite_url):
    """Abre la malla de prueba con el avance vacío y lo deja vacío al terminar."""
    url = f"{suite_url}/core/api/v1/espacio/estado/malla/{CARRERA}"
    pagina.request.delete(url)
    abrir(pagina, f"{suite_url}/apps/malla/ver.html?c={CARRERA}")
    yield pagina
    pagina.request.delete(url)


def test_portada_lista_todas_las_carreras_y_busca(pagina, suite_url):
    abrir(pagina, suite_url + "/apps/malla/index.html")
    tarjetas = pagina.locator("#grid a.card")
    assert tarjetas.count() == len(INDICE) == 10
    assert pagina.locator("#st-asig").inner_text() == f"{sum(c['nCursos'] for c in INDICE):,}".replace(",", ".")
    pagina.fill("#q", "minas")
    assert tarjetas.count() == 1 and "Minas" in tarjetas.first.inner_text()
    pagina.fill("#q", "informatica")  # sin tilde también encuentra
    assert tarjetas.count() == 2
    pagina.fill("#q", '<img src=x onerror="window.__xss=1">')
    assert pagina.locator("#grid img").count() == 0 and pagina.evaluate("window.__xss") is None
    assert "Sin resultados" in pagina.locator("#grid").inner_text()


@pytest.mark.parametrize("carrera", [c["slug"] for c in INDICE])
def test_cada_malla_se_dibuja_completa(pagina, suite_url, carrera):
    errores = []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    abrir(pagina, f"{suite_url}/apps/malla/ver.html?c={carrera}")
    pagina.wait_for_function("() => !document.getElementById('board').hasAttribute('aria-busy')")
    esperados = cursos(carrera)
    assert pagina.locator("#board button.card").count() == len(esperados)
    assert pagina.locator("svg.arrows path.edge").count() == sum(len(c["requisitos"]) for c in esperados)
    assert not errores


def test_detalle_muestra_prerrequisitos_y_lo_que_habilita(malla):
    curso = next(c for c in cursos(CARRERA) if len(c["requisitos"]) >= 1)
    malla.locator(f'button.card[data-code="{curso["codigo"]}"]').click()
    panel = malla.locator("#drawer")
    assert panel.locator("#dw-name").inner_text() == curso["nombre"]
    chips = panel.locator("#dw-prq .prq-chip")
    assert chips.count() == len(curso["requisitos"])
    # navegar al prerrequisito desde el panel
    chips.first.click()
    assert panel.locator("#dw-code").inner_text() == curso["requisitos"][0]


def test_avance_se_guarda_en_la_cuenta_y_habilita_asignaturas(malla, browser, estado_sesion, suite_url):
    lista = cursos(CARRERA)
    base = next(c for c in lista if not c["requisitos"] and any(c["codigo"] in d["requisitos"] for d in lista))
    dependiente = next(d for d in lista if d["requisitos"] == [base["codigo"]])
    tarjeta_dep = malla.locator(f'button.card[data-code="{dependiente["codigo"]}"]')
    assert "locked" in tarjeta_dep.get_attribute("class")

    malla.locator(f'button.card[data-code="{base["codigo"]}"]').click()
    malla.locator("#dw-aprob").click()
    malla.keyboard.press("Escape")
    assert re.search(r"\bavail\b", tarjeta_dep.get_attribute("class")), "el dependiente debe quedar «cursable»"
    assert tarjeta_dep.get_attribute("aria-label").endswith(", cursable")
    malla.locator("#prog-sync").filter(has_text="Guardado en tu cuenta").wait_for()
    assert malla.locator("#prog-aprob").inner_text() == "1"

    # Otro «equipo»: contexto nuevo con la misma sesión, sin el localStorage del anterior
    otro = browser.new_context(storage_state={"cookies": malla.context.cookies(), "origins": []})
    p2 = otro.new_page()
    abrir(p2, f"{suite_url}/apps/malla/ver.html?c={CARRERA}")
    p2.wait_for_function("() => document.getElementById('prog-aprob').textContent === '1'")
    assert "done" in p2.locator(f'button.card[data-code="{base["codigo"]}"]').get_attribute("class")
    abrir(p2, suite_url + "/apps/malla/index.html")
    primera = p2.locator("#grid a.card").first
    primera.filter(has_text="Tu avance").wait_for()
    assert "Civil Informática" in primera.inner_text()
    otro.close()


def test_avisa_si_una_aprobada_no_tiene_sus_prerrequisitos(malla):
    curso = next(c for c in cursos(CARRERA) if c["requisitos"])
    malla.locator(f'button.card[data-code="{curso["codigo"]}"]').click()
    malla.locator("#dw-aprob").click()
    nota = malla.locator("#dw-nota")
    assert nota.is_visible() and "falta" in nota.inner_text()


def test_avance_antiguo_del_navegador_se_importa_a_la_cuenta(pagina, suite_url):
    cfg = json.loads((DATOS / f"{CARRERA}.json").read_text(encoding="utf-8"))["config"]
    url = f"{suite_url}/core/api/v1/espacio/estado/malla/{CARRERA}"
    pagina.request.delete(url)
    primero = cursos(CARRERA)[0]["codigo"]
    abrir(pagina, suite_url + "/apps/malla/index.html")
    pagina.evaluate("([k, v]) => localStorage.setItem(k, v)", [cfg["claveAvance"], json.dumps([primero])])
    abrir(pagina, f"{suite_url}/apps/malla/ver.html?c={CARRERA}")
    pagina.wait_for_function("() => document.getElementById('prog-aprob').textContent === '1'")
    pagina.locator("#prog-sync").filter(has_text="Guardado en tu cuenta").wait_for()
    assert pagina.request.get(url).json()["datos"]["aprobadas"] == [primero]
    assert pagina.evaluate("k => localStorage.getItem(k)", cfg["claveAvance"]) is None
    pagina.request.delete(url)


def test_reiniciar_borra_el_avance(malla):
    primero = cursos(CARRERA)[0]["codigo"]
    malla.locator(f'button.card[data-code="{primero}"] .chk').click()
    assert malla.locator("#prog-aprob").inner_text() == "1"
    malla.once("dialog", lambda d: d.accept())
    malla.locator("#prog-reset").click()
    assert malla.locator("#prog-aprob").inner_text() == "0"


def test_datos_de_malla_sin_inconsistencias():
    for c in INDICE:
        lista = cursos(c["slug"])
        codigos = {x["codigo"] for x in lista}
        assert len(codigos) == len(lista), f"{c['slug']}: códigos repetidos"
        celdas = [(x["semestre"], x["lane"]) for x in lista]
        assert len(set(celdas)) == len(celdas), f"{c['slug']}: dos asignaturas en la misma celda"
        for x in lista:
            for r in x["requisitos"]:
                assert r in codigos, f"{c['slug']}: {x['codigo']} exige {r}, que no existe"
