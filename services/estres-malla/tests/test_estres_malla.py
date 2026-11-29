from pathlib import Path

import pytest
from django.core.management import call_command
from django.test import override_settings
from suite_sso import COOKIE_NAME, SuiteIdentity, emitir_token

from accounts.models import Organization, User
from malla.models import AnalisisMalla, Carrera

pytestmark = pytest.mark.django_db
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
CLAVE = "clave-de-prueba-123"


@pytest.fixture
def carrera():
    call_command("inicializar_mallaiq", verbosity=0)
    return Carrera.objects.get(codigo="UNAB12210")


@pytest.fixture
def docente(carrera):
    return User.objects.create_user(username="docente", password=CLAVE, organization=carrera.organization,
                                    rol=User.Rol.DOCENTE)


def test_salud(client):
    r = client.get("/salud/")
    assert r.status_code == 200 and r.json()["bd"] == "ok"


def test_login_local_y_dashboard_lista_carreras_en_sidebar(client, docente):
    r = client.post("/accounts/login/", {"username": "docente", "password": CLAVE})
    assert r.status_code == 302
    html = client.get("/").content.decode()
    assert "Ingeniería Civil en Informática" in html


def test_login_no_redirige_a_sitios_externos(client, docente):
    r = client.post("/accounts/login/?next=https://malicioso.example", {"username": "docente", "password": CLAVE})
    assert r["Location"] == "/"


def test_analisis_completo_con_archivos_de_ejemplo(client, docente, carrera):
    client.force_login(docente)
    with (EJEMPLOS / "malla.xlsx").open("rb") as m, (EJEMPLOS / "actas.xlsx").open("rb") as a:
        r = client.post(f"/carrera/{carrera.pk}/subir/",
                        {"archivo_malla": m, "archivo_actas": a, "periodo": "202510"})
    assert r.status_code == 302, r.content[:500]
    analisis = AnalisisMalla.objects.get()
    assert analisis.estado == AnalisisMalla.Estado.LISTO and analisis.n_asignaturas > 0
    assert client.get(f"/analisis/{analisis.pk}/").status_code == 200
    assert client.get(f"/analisis/{analisis.pk}/api/").json()["n_asignaturas"] == analisis.n_asignaturas


def test_analisis_con_malla_del_catalogo(client, docente, carrera):
    client.force_login(docente)
    with (EJEMPLOS / "actas.xlsx").open("rb") as a:
        r = client.post(f"/carrera/{carrera.pk}/subir/",
                        {"malla_slug": "civil-informatica", "archivo_actas": a, "periodo": "202510"})
    assert r.status_code == 302
    assert AnalisisMalla.objects.get().malla_catalogo_slug == "civil-informatica"


def test_aislamiento_entre_instituciones(client, docente, carrera):
    otra = Organization.objects.create(nombre="Otra U", slug="otra")
    intruso = User.objects.create_user(username="intruso", password=CLAVE, organization=otra, rol=User.Rol.DOCENTE)
    client.force_login(intruso)
    assert client.get(f"/carrera/{carrera.pk}/").status_code == 404


@override_settings(SUITE_MODE="suite")
def test_modo_suite_aprovisiona_usuario_e_institucion(client, carrera):
    token = emitir_token(SuiteIdentity(sub="9", email="paula@unab.cl", nombre="Paula Rojas", organizacion="unab",
                                       organizacion_nombre="Universidad Andrés Bello",
                                       roles=("staff",), modulos=("estres-malla",)))
    client.cookies[COOKIE_NAME] = token
    r = client.get("/")
    assert r.status_code == 200
    u = User.objects.get(username="paula@unab.cl")
    assert u.organization.slug == "unab" and u.rol == User.Rol.DOCENTE and not u.has_usable_password()
    assert 'id="suite-bar"' in r.content.decode()


@override_settings(SUITE_MODE="suite")
def test_modo_suite_sin_cookie_redirige_a_core(client):
    r = client.get("/")
    assert r.status_code == 302 and r["Location"].startswith("/core/ingresar/")


@override_settings(SUITE_MODE="suite")
def test_modo_suite_actualiza_rol_si_cambia_en_sso(client, carrera):
    # Primera entrada como staff/docente
    token1 = emitir_token(SuiteIdentity(sub="10", email="carlos@unab.cl", nombre="Carlos Soto", organizacion="unab",
                                        roles=("staff",), modulos=("estres-malla",)))
    client.cookies[COOKIE_NAME] = token1
    r1 = client.get("/")
    assert r1.status_code == 200
    u = User.objects.get(username="carlos@unab.cl")
    assert u.rol == User.Rol.DOCENTE

    # Segunda entrada con rol promovido a admin_institucion
    token2 = emitir_token(SuiteIdentity(sub="10", email="carlos@unab.cl", nombre="Carlos Soto", organizacion="unab",
                                        roles=("admin_institucion",), modulos=("estres-malla",)))
    client.cookies[COOKIE_NAME] = token2
    r2 = client.get("/")
    assert r2.status_code == 200
    u.refresh_from_db()
    assert u.rol == User.Rol.ORG_ADMIN


def test_calcular_metricas_grafo_curricular_analytics():
    import pandas as pd
    from malla.engine import calcular_metricas_grafo

    # Cadena A101 -> B201 -> C301 y rama paralela B201 -> D302, más nodo aislado E101
    df = pd.DataFrame([
        {"codigo": "MAT101", "prerrequisitos": "—"},
        {"codigo": "MAT201", "prerrequisitos": "MAT101"},
        {"codigo": "INF301", "prerrequisitos": "MAT201"},
        {"codigo": "INF302", "prerrequisitos": "MAT201"},
        {"codigo": "HUM101", "prerrequisitos": "—"},
    ])
    res = calcular_metricas_grafo(df)
    assert res["tiene_ciclos"] is False
    assert res["n_aristas"] == 3
    # MAT101 bloquea 3 cursos (MAT201, INF301, INF302) y está en camino de largo 3 -> c = 6
    assert res["por_codigo"]["MAT101"] == {"factor_bloqueo": 3, "factor_retraso": 3, "complejidad": 6}
    # MAT201 bloquea 2 cursos y está en camino de largo 3 -> c = 5
    assert res["por_codigo"]["MAT201"] == {"factor_bloqueo": 2, "factor_retraso": 3, "complejidad": 5}
    # HUM101 aislado -> b = 0, d = 1, c = 1
    assert res["por_codigo"]["HUM101"] == {"factor_bloqueo": 0, "factor_retraso": 1, "complejidad": 1}


# ── Lectura flexible, datos reales, reporte seguro y plantillas ─────────────────────────────

def _xlsx(tmp_path, nombre, filas, hoja="Hoja1"):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = hoja
    for f in filas:
        ws.append(f)
    ruta = tmp_path / nombre
    wb.save(ruta)
    return ruta


def _malla_y_actas(tmp_path, nombre_raro="Cálculo II"):
    malla = _xlsx(tmp_path, "malla.xlsx", [
        ["Universidad de prueba"], [],  # el encabezado no está en la primera fila
        ["Prerrequisitos", "ÁREA", "codigo", "Nombre Asignatura", "Créditos SCT", "SEMESTRE"],  # orden cambiado
        ["—", "Básicas", "MAT101", "Cálculo I", 6, 1],
        ["—", "Computación", "INF101", "Programación", 6, 1],
        ["MAT101", "Básicas", "MAT201", nombre_raro, 6, 2],
        ["INF101, MAT101", "Computación", "INF201", "Estructuras de Datos", 6, 2],
        ["INF201", "Computación", "INF301", "Algoritmos", 6, 3],
    ])
    actas = _xlsx(tmp_path, "actas.xlsx", [
        ["Reporte de actas"],
        ["Código", "Asignatura", "%reprobación 202320", "%reprobación 202520", "%reprobación 202510"],
        ["MAT101", "Cálculo I", 90, 40, 30],   # se promedian las dos más recientes: 202520 y 202510
        ["MAT201", "Cálculo II", None, "20%", None],
        ["INF201", "Estructuras", None, None, 50],
        ["ZZZ999", "No está en la malla", 10, 10, 10],
    ])
    return malla, actas


def test_lectura_flexible_de_malla_y_actas(tmp_path):
    from malla.engine import leer_actas, leer_malla
    malla, actas = _malla_y_actas(tmp_path)
    m = leer_malla(malla)
    assert list(m["codigo"]) == ["MAT101", "INF101", "MAT201", "INF201", "INF301"]
    assert list(m["semestre"]) == [1, 1, 2, 2, 3] and m.loc[3, "area"] == "Computación"
    assert m.loc[3, "prerrequisitos"] == "INF101, MAT101" and m.loc[0, "creditos"] == 6
    a = leer_actas(actas).set_index("codigo")
    assert a.loc["MAT101", "pct_aprob"] == 65.0          # 100 − (40+30)/2: ignora el período viejo (90)
    assert a.loc["MAT201", "pct_aprob"] == 80.0          # «20%» como texto
    assert a.loc["INF201", "pct_aprob"] == 50.0


def test_sin_datos_no_se_inventan_porcentajes(tmp_path):
    from malla.engine import procesar
    malla, actas = _malla_y_actas(tmp_path)
    res = procesar(malla, actas)
    df = res["df"].set_index("codigo")
    # INF101 e INF301 no están en las actas: quedan sin dato, sin porcentaje ni e(v)
    assert df.loc["INF101", "es_estimado"] and df["pct_aprob"].isna().sum() == 2
    assert res["n_con_datos"] == 3 and res["pct_promedio"] == round((65 + 80 + 50) / 3, 1)
    assert {r["codigo"] for r in res["ranking"]} == {"MAT101", "MAT201", "INF201"}
    assert any("ZZZ999" in a for a in res["avisos"]) and any("no aparecen en las actas" in a for a in res["avisos"])


def test_ranking_de_estres_ordenado_por_e_v(tmp_path):
    from malla.engine import procesar
    malla, actas = _malla_y_actas(tmp_path)
    ranking = procesar(malla, actas)["ranking"]
    # MAT101: b=3 (MAT201, INF201, INF301), d=3 → c=6; e = 6 × 0,35 = 2,1 → primero
    assert ranking[0]["codigo"] == "MAT101" and ranking[0]["estres"] == 2.1
    assert [r["estres"] for r in ranking] == sorted((r["estres"] for r in ranking), reverse=True)


def test_reporte_escapa_nombres_maliciosos(tmp_path):
    from types import SimpleNamespace

    from malla.engine import generar_html, procesar
    malla, actas = _malla_y_actas(tmp_path, nombre_raro='</script><img src=x onerror="alert(1)">')
    carrera = SimpleNamespace(nombre="Carrera <b>X</b>", codigo="C1", campus="", umbral_verde=85,
                              umbral_amarillo=70, umbral_naranjo=55)
    html = generar_html(procesar(malla, actas), carrera, "202510")
    assert "<img src=x" not in html and "</script><img" not in html
    assert "Carrera &lt;b&gt;X&lt;/b&gt;" in html and "<b>X</b>" not in html
    assert html.count("</script>") == 1   # solo el cierre del script propio


def test_errores_de_formato_con_mensaje_claro(client, docente, carrera, tmp_path):
    client.force_login(docente)
    malla, _ = _malla_y_actas(tmp_path)
    sin_reprob = _xlsx(tmp_path, "otra.xlsx", [["Código", "Asignatura"], ["MAT101", "Cálculo I"]])
    with malla.open("rb") as m, sin_reprob.open("rb") as a:
        r = client.post(f"/carrera/{carrera.pk}/subir/", {"archivo_malla": m, "archivo_actas": a, "periodo": "202510"})
    html = r.content.decode()
    assert r.status_code == 200 and "% reprobación" in html and "Traceback" not in html
    assert AnalisisMalla.objects.get().estado == AnalisisMalla.Estado.ERROR


def test_rechaza_archivos_que_no_son_xlsx_y_periodo_invalido(client, docente, carrera, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile
    client.force_login(docente)
    r = client.post(f"/carrera/{carrera.pk}/subir/", {
        "archivo_malla": SimpleUploadedFile("malla.csv", b"a,b"),
        "archivo_actas": SimpleUploadedFile("actas.xlsx", b"x"), "periodo": "2025/10 <x>"})
    html = r.content.decode()
    assert "debe ser un Excel .xlsx" in html and "El período debe tener" in html
    assert not AnalisisMalla.objects.exists()


def test_plantillas_descargables_se_leen_con_el_motor(client, docente, tmp_path):
    from malla.engine import procesar
    client.force_login(docente)
    rutas = {}
    for nombre in ("malla", "actas"):
        r = client.get(f"/plantillas/{nombre}.xlsx")
        assert r.status_code == 200 and r["Content-Type"].startswith("application/vnd.openxml")
        rutas[nombre] = tmp_path / f"{nombre}.xlsx"
        rutas[nombre].write_bytes(r.content)
    res = procesar(rutas["malla"], rutas["actas"])
    assert res["n_asignaturas"] == 5 and res["n_con_datos"] == 5
    assert client.get("/plantillas/otra.xlsx").status_code == 404


def test_visor_aisla_el_reporte_en_un_iframe_sandbox(client, docente, carrera):
    client.force_login(docente)
    with (EJEMPLOS / "malla.xlsx").open("rb") as m, (EJEMPLOS / "actas.xlsx").open("rb") as a:
        client.post(f"/carrera/{carrera.pk}/subir/", {"archivo_malla": m, "archivo_actas": a, "periodo": "202510"})
    html = client.get(f"/analisis/{AnalisisMalla.objects.get().pk}/").content.decode()
    assert 'sandbox="allow-scripts"' in html and "allow-same-origin" not in html


def test_calcular_metricas_grafo_detecta_ciclo():
    import pandas as pd
    from malla.engine import calcular_metricas_grafo

    df = pd.DataFrame([
        {"codigo": "INF101", "prerrequisitos": "INF102"},
        {"codigo": "INF102", "prerrequisitos": "INF101"},
    ])
    assert calcular_metricas_grafo(df)["tiene_ciclos"] is True

