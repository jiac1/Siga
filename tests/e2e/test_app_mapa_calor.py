"""Mapa de Calor: programación + inventario → ocupación, salas libres filtrables y análisis compartido en la cuenta."""

from conftest import abrir
from test_accesibilidad import _auditar


def descargar(pagina, url):
    r = pagina.request.get(url)
    assert r.status == 200
    return r.body()


def test_programacion_e_inventario_generan_mapa_y_se_comparten(pagina, suite_url, tmp_path):
    base = f"{suite_url}/mapa-calor"
    prog, inv = tmp_path / "programacion.xlsx", tmp_path / "inventario.xlsx"
    prog.write_bytes(descargar(pagina, f"{base}/plantillas/programacion.xlsx"))
    inv.write_bytes(descargar(pagina, f"{base}/plantillas/inventario.xlsx"))
    pagina.request.delete(f"{suite_url}/core/api/v1/espacio/estado/mapa-calor/ultimo")

    abrir(pagina, base + "/")
    pagina.set_input_files("#file-input", str(prog))
    pagina.set_input_files("#inv-input", str(inv))
    pagina.click("#btn-submit")
    pagina.locator(".avisos").wait_for()
    assert "Inventario de salas: 4 salas." in pagina.locator(".avisos").inner_text()
    _auditar(pagina)

    # Se guarda en la cuenta para el resto de la Suite
    pagina.locator("#compartir:not([hidden])").wait_for()
    assert "guardado en tu cuenta" in pagina.locator("#compartir").inner_text()
    estado = pagina.request.get(f"{suite_url}/core/api/v1/espacio/estado/mapa-calor/ultimo").json()
    salas = {s["k"]: s for s in estado["datos"]["salas"]}
    assert salas["B1-AUD-1"]["c"] == 120 and salas["B1-AUD-1"]["o"] == [0] * 6
    assert estado["datos"]["archivo"] == "programacion.xlsx"

    # Salas libres filtradas por capacidad: solo el auditorio cabe 100 personas
    pagina.get_by_role("button", name="Salas libres").click()
    pagina.fill("#filtro-cap", "100")
    visibles = pagina.locator("#tabla-libres .sala-chip:visible")
    assert visibles.count() == 20 * 6  # el auditorio, libre en todos los módulos de la semana
    assert all("AUD-1" in t for t in visibles.all_inner_texts()[:5])
    pagina.fill("#filtro-cap", "")
    pagina.select_option("#filtro-ed-libres", "A2")
    assert all(t.startswith("A2-") for t in pagina.locator("#tabla-libres .sala-chip:visible").all_inner_texts())
