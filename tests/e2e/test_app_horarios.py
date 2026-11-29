"""Generador de horarios: carga accesible, ejemplo de punta a punta, topes reales y textos del archivo escapados."""

from conftest import abrir
from test_accesibilidad import _auditar


def _abrir_horarios(pagina, suite_url):
    abrir(pagina, f"{suite_url}/apps/horarios/index.html")
    pagina.wait_for_function("() => window.SuiteUCTP && typeof XLSX !== 'undefined'")


def test_ejemplo_de_punta_a_punta(pagina, suite_url, tmp_path):
    _abrir_horarios(pagina, suite_url)
    _auditar(pagina)

    # Las zonas de carga se alcanzan con teclado (el input está oculto a la vista, no al foco)
    pagina.focus("#fileData")
    assert pagina.evaluate("document.activeElement.id") == "fileData"

    # Un archivo que no es Excel se rechaza con un mensaje claro
    txt = tmp_path / "notas.txt"
    txt.write_text("hola", encoding="utf-8")
    pagina.set_input_files("#fileData", str(txt))
    pagina.locator("#hint.err").wait_for()
    assert "no es un Excel" in pagina.inner_text("#hint")

    # Formatos de referencia descargables
    for href in ("ejemplos/horarios_prueba.xlsx", "ejemplos/malla_horarios_prueba.xlsx"):
        r = pagina.request.get(f"{suite_url}/apps/horarios/{href}")
        assert r.status == 200 and r.body()[:2] == b"PK"

    pagina.click("#btnEjemplo")
    pagina.wait_for_function("() => document.getElementById('hint').textContent.includes('Ejemplo cargado')")
    assert pagina.input_value("#selProg") == "ICINF"
    assert pagina.input_value("#selSem") == "2"

    pagina.click("#btnGen")
    pagina.wait_for_function("() => document.getElementById('hint').textContent.startsWith('Listo')")
    tabs = pagina.locator("#tabs .tab").all_inner_texts()
    # 3 asignaturas × 2 secciones sin cruces = 8 combinaciones, todas sin topes
    assert tabs[0] == "Horario completo" and len(tabs) == 9
    assert "0 conflictos de sala (H2) y 0 conflictos de docente (H3)" in pagina.inner_text("#auditBox")
    assert pagina.locator("#legend .it").count() == 3

    pagina.get_by_role("button", name="Horario alumno 1").click()
    assert pagina.get_attribute("#tabs .tab:nth-child(2)", "aria-pressed") == "true"
    assert "H1: 0 topes" in pagina.inner_text("#uctpBar")
    # Cada asignatura aparece en el horario de alumno con una sola sección
    textos = pagina.locator("#gridHost .ev").all_inner_texts()
    for codigo in ("CINF201", "PTEC201", "MAT201"):
        assert len({t.split(", NRC ")[1].split(",")[0] for t in textos if t.startswith(codigo)}) == 1
    _auditar(pagina)


def test_modulos_diurnos_y_vespertinos_que_se_cruzan_son_tope(pagina, suite_url):
    _abrir_horarios(pagina, suite_url)
    r = pagina.evaluate(
        """() => {
          const U = window.SuiteUCTP;
          const fila = (curso, nrc, horario, sala) => ({
            CURSO: curso, NRC: nrc, HORARIO: horario, ACTIVIDAD: "TEO", NOMBRE: "", RUT_PROF: "",
            ROOM_CODE: sala, EDIFICIO: "A1", CUPOS: 30, INSCRITOS: 0, RESTRICCIONES_PROGRAMA: "X",
            NOMBRE_CURSO: curso,
          });
          // M13 (19:30–20:15) y M16 (19:45–20:30): números distintos, misma hora real
          const filas = [fila("AAA101", "1", ".Lu 13 - 13", "301"), fila("BBB101", "2", ".Lu 16 - 16", "301")];
          const aud = U.auditarConflictosOferta(filas, segmentosDeFila);
          return {
            cruce: U.seSolapan(new Set(["Lunes|13"]), new Set(["Lunes|16"])),
            otroDia: U.seSolapan(new Set(["Lunes|13"]), new Set(["Martes|16"])),
            contiguos: U.seSolapan(new Set(["Lunes|12"]), new Set(["Lunes|13"])),
            reloj1900: modulosEnRangoHorario(19 * 60, 20 * 60 + 30),
            reloj1830: modulosEnRangoHorario(18 * 60 + 30, 20 * 60 + 15),
            horarios: generarHorariosAlumno(filas, "optimo", "cualquiera").horarios.length,
            base: generarHorariosAlumno(filas, "aleatorio", "cualquiera").horarios.length,
            salas: aud.salas.map(c => [c.modulo, c.moduloCruce, c.nrcs]),
          };
        }"""
    )
    assert r["cruce"] is True and r["otroDia"] is False and r["contiguos"] is False
    # Un bloque de reloj cae en UNA familia de módulos, no en las dos
    assert r["reloj1900"] == [15, 16]
    assert r["reloj1830"] == [12, 13]
    # Las únicas secciones se cruzan: no hay horario de alumno "sin topes" que ofrecer
    assert r["horarios"] == 0 and r["base"] == 0
    assert r["salas"] == [[13, 16, ["1", "2"]]]


def test_textos_del_archivo_no_se_ejecutan(pagina, suite_url):
    _abrir_horarios(pagina, suite_url)
    pagina.evaluate(
        """() => {
          const malo = '<img src=x onerror="window.__xss=1">';
          DATA_ROWS = [{
            CURSO: malo, NRC: "9", SECCION: "1", HORARIO: ".Lu 1 - 2", ACTIVIDAD: "TEO",
            NOMBRE: malo, RUT_PROF: "", ROOM_CODE: malo, EDIFICIO: "", CUPOS: 10, INSCRITOS: 1,
            // Intenta salirse del atributo value del <option> (sin espacios ni "/", que el parser corta)
            RESTRICCIONES_PROGRAMA: 'PROG"onfocus="x', NOMBRE_CURSO: malo,
          }];
          poblarProgramas();
          actualizarBoton();
        }"""
    )
    pagina.click("#btnGen")
    pagina.wait_for_function("() => document.getElementById('hint').textContent.startsWith('Listo')")
    opcion = pagina.locator("#selProg option")
    assert opcion.count() == 1 and opcion.get_attribute("onfocus") is None
    assert opcion.get_attribute("value") == 'PROG"ONFOCUS="X'
    assert pagina.locator("#results img, #legend img").count() == 0
    assert pagina.evaluate("window.__xss") is None
    assert '<img src=x onerror="window.__xss=1">' in pagina.inner_text("#legend")
