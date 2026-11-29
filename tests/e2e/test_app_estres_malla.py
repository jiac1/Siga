"""Estrés de malla: plantillas → análisis desde la pantalla real → reporte con ranking e(v), aislado y accesible."""

from conftest import abrir
from test_accesibilidad import _auditar


def descargar(pagina, url):
    r = pagina.request.get(url)
    assert r.status == 200
    return r.body()


def test_analisis_con_plantillas_muestra_ranking_y_detalle(pagina, suite_url, tmp_path):
    base = f"{suite_url}/estres-malla"
    malla, actas = tmp_path / "malla.xlsx", tmp_path / "actas.xlsx"
    malla.write_bytes(descargar(pagina, f"{base}/plantillas/malla.xlsx"))
    actas.write_bytes(descargar(pagina, f"{base}/plantillas/actas.xlsx"))

    # Desde el panel: primera carrera → «Nuevo análisis»
    abrir(pagina, base + "/")
    pagina.locator(".carrera-card").first.click()
    pagina.get_by_role("link", name="Nuevo análisis").click()
    _auditar(pagina)

    # Validación en el navegador: sin archivos no envía y lo dice en la página
    pagina.get_by_role("button", name="Generar análisis").click()
    assert "Sube el archivo de actas." in pagina.locator("#errorForm").inner_text()

    pagina.fill("#id_periodo", "202510")
    pagina.set_input_files("#id_malla", str(malla))
    pagina.set_input_files("#id_actas", str(actas))
    pagina.get_by_role("button", name="Generar análisis").click()
    pagina.wait_for_url("**/analisis/*/")
    _auditar(pagina)

    # El reporte va en un iframe aislado (origen opaco) y sus datos salen de las plantillas
    iframe = pagina.locator("iframe.dashboard-frame")
    assert iframe.get_attribute("sandbox") == "allow-scripts"
    reporte = pagina.frame_locator("iframe.dashboard-frame")
    filas = reporte.locator("#ranking tr")
    filas.first.wait_for()
    assert filas.count() == 5
    # Cálculo I (MAT101): c = b 2 + d 3 = 5 y 40 % de reprobación → e = 2,00, el mayor de la plantilla
    assert "Cálculo I" in filas.first.inner_text() and "2,00" in filas.first.inner_text()
    assert reporte.locator("#kpis").inner_text().count("5/5") == 1

    # Detalle por teclado: foco en una asignatura de la malla + Enter
    reporte.locator(".cel").first.focus()
    pagina.keyboard.press("Enter")
    assert "Bloqueo b(v)" in reporte.locator("#detalle").inner_text()

    # Cambiar a «Índice de estrés» recolorea la malla con e(v)
    reporte.get_by_role("button", name="Índice de estrés").click()
    assert reporte.locator(".cel .vl").first.inner_text().startswith("e = ")
