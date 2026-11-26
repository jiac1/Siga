"""Convalidación: el postulante envía y consulta; la Dirección de Carrera revisa, resuelve y consulta la base."""

import re

from conftest import abrir

POSTULANTE = {
    "tipo_documento": "rut",
    "documento": "11.111.111-1",
    "nombres": "Prueba",
    "apellidos": "E2E",
    "correo": "postulante-e2e@example.com",
    "consentimiento": True,
    "carrera_destino": "unab-ingenieria-civil-informatica",
    "carrera_origen": "usach-civil-informatica",
    "asignaturas": [
        {"nombre": "Cálculo I para Ingeniería", "nota": "5.5", "aprobada": True},
        {"nombre": "Procesamiento de Señales e Imágenes"},
    ],
}


def test_flujo_postulante_y_direccion_de_carrera(pagina, pagina_anonima, suite_url):
    r = pagina_anonima.request.post(f"{suite_url}/core/api/v1/convalidaciones/solicitudes", data=POSTULANTE)
    assert r.status == 201, r.text()
    folio = r.json()["folio"]

    # El postulante consulta: aún en la bandeja
    abrir(pagina_anonima, f"{suite_url}/apps/convalidacion/estado.html")
    pagina_anonima.fill("#folio", folio.lower())
    pagina_anonima.fill("#correo", POSTULANTE["correo"])
    pagina_anonima.click("#btn")
    res = pagina_anonima.locator("#resultado")
    res.wait_for()
    assert folio in res.inner_text() and "Recibida" in res.inner_text()

    # La Dirección de Carrera la encuentra en su bandeja
    abrir(pagina, f"{suite_url}/apps/convalidacion/gestion.html")
    pagina.fill("#buscar", folio)
    fila = pagina.locator(f'.cv-fila[data-folio="{folio}"]')
    fila.click()
    pagina.locator("#det-titulo").wait_for()
    assert "Prueba E2E" in pagina.locator("#det-titulo").inner_text()
    items = pagina.locator("#items .cv-item")
    assert items.count() == 2

    # No se puede resolver con pendientes
    pagina.click("#resolver")
    pagina.wait_for_function("() => document.getElementById('error-resolver').innerText.includes('sin decidir')")

    # Aprobar la primera (con la asignatura UNAB elegida) y rechazar la segunda
    primera, segunda = items.nth(0), items.nth(1)
    sel = primera.locator("select")
    if not sel.input_value():
        sel.select_option(index=1)
    elegida = sel.locator("option:checked").inner_text()
    primera.get_by_role("button", name="Aprobar").click()
    assert re.search("aprobadas?", pagina.locator("#det-resumen").inner_text())
    pagina.locator("#items .cv-item.aprobada").wait_for()
    segunda = pagina.locator("#items .cv-item").nth(1)
    segunda.get_by_role("button", name="Rechazar").click()
    pagina.locator("#items .cv-item.rechazada").wait_for()
    assert "0 pendientes" in pagina.locator("#det-resumen").inner_text()

    pagina.fill("#obs", "Presentar el programa de Señales para una segunda revisión.")
    pagina.click("#resolver")
    pagina.get_by_text("Resolución", exact=True).wait_for()
    assert "Resuelta" in pagina.locator("#vista-detalle .cv-badge").first.inner_text()

    # El postulante ve el resultado con las observaciones
    pagina_anonima.click("#btn")
    pagina_anonima.wait_for_function("() => document.getElementById('resultado').innerText.includes('Resuelta')")
    texto = res.inner_text()
    assert "segunda revisión" in texto and "Convalidación aprobada" in texto
    assert elegida.split(" · ")[-1] in texto

    # La decisión queda en la base de equivalencias como precedente (Cálculo es del catálogo USACH)
    pagina.click("#tab-base")
    pagina.fill("#q", "Cálculo I")
    pagina.select_option("#destino", "unab-ingenieria-civil-informatica")
    pagina.get_by_role("button", name="Buscar").click()
    pagina.locator("#resultados-base article").first.wait_for()
    assert pagina.locator("#resultados-base").inner_text()


def test_estado_con_folio_o_correo_incorrecto(pagina_anonima, suite_url):
    abrir(pagina_anonima, f"{suite_url}/apps/convalidacion/estado.html")
    pagina_anonima.fill("#folio", "abc")
    pagina_anonima.fill("#correo", "x@example.com")
    pagina_anonima.click("#btn")
    assert "CV-" in pagina_anonima.locator("#error").inner_text()
    pagina_anonima.fill("#folio", "CV-00000000")
    pagina_anonima.click("#btn")
    pagina_anonima.wait_for_function("() => document.getElementById('error').innerText.includes('No encontramos')")
    assert pagina_anonima.locator("#resultado").is_hidden()


def test_gestion_exige_sesion(pagina_anonima, suite_url):
    abrir(pagina_anonima, f"{suite_url}/apps/convalidacion/gestion.html")
    pagina_anonima.wait_for_url(re.compile(r"/core/ingresar/"))


def test_base_de_equivalencias_busca_por_codigo(pagina, suite_url):
    abrir(pagina, f"{suite_url}/apps/convalidacion/gestion.html")
    pagina.click("#tab-base")
    pagina.fill("#q", "MA1001")
    pagina.select_option("#destino", "unab-ingenieria-civil-informatica")
    pagina.get_by_role("button", name="Buscar").click()
    tarjeta = pagina.locator("#resultados-base article").first
    tarjeta.wait_for()
    assert "MA1001" in tarjeta.inner_text() and "Introducción al Cálculo" in tarjeta.inner_text()
    assert tarjeta.locator(".cv-badge").first.inner_text() in (
        "Ya homologada",
        "Sin precedentes",
        "Sin homologación vigente",
    )
    pagina.fill("#q", "zzzzzz-no-existe")
    pagina.get_by_role("button", name="Buscar").click()
    pagina.get_by_text("No hay asignaturas de origen").wait_for()
