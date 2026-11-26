"""Espacio de trabajo: el estado de cada app acompaña a la cuenta, no al navegador."""

import pytest

from espacio.models import EstadoApp

pytestmark = pytest.mark.django_db
CLAVE = "Clave-Segura-2026"
URL = "/core/api/v1/espacio/estado/malla/civil-informatica"


def ingresar(client, email="estudiante@unab.cl"):
    r = client.post("/core/api/v1/auth/login", {"email": email, "password": CLAVE}, content_type="application/json")
    assert r.status_code == 200


def test_sin_sesion_no_hay_acceso(client, suite):
    assert client.get(URL).status_code in (401, 403)


def test_guardar_y_leer_avance(client, suite, crear_usuario):
    crear_usuario()
    ingresar(client)
    assert client.get(URL).json()["datos"] is None
    r = client.put(
        URL,
        {"titulo": "Ingeniería Civil Informática", "datos": {"aprobadas": ["FMMP012", "CINF101"]}},
        content_type="application/json",
    )
    assert r.status_code == 200
    r = client.get(URL)
    assert r.json()["datos"] == {"aprobadas": ["FMMP012", "CINF101"]}
    assert [e["clave"] for e in client.get("/core/api/v1/espacio/estado/malla").json()] == ["civil-informatica"]
    assert client.get("/core/api/v1/espacio/recientes").json()[0]["titulo"] == "Ingeniería Civil Informática"


def test_el_estado_es_de_cada_usuario(client, suite, crear_usuario):
    crear_usuario()
    crear_usuario(email="otra@unab.cl")
    ingresar(client)
    client.put(URL, {"datos": {"aprobadas": ["X"]}}, content_type="application/json")
    client.post("/core/salir/")
    client.cookies.clear()
    ingresar(client, "otra@unab.cl")
    assert client.get(URL).json()["datos"] is None


def test_modulo_no_habilitado_se_rechaza(client, suite, crear_usuario):
    crear_usuario()  # estudiante: no tiene Mapa de Calor
    ingresar(client)
    r = client.put("/core/api/v1/espacio/estado/mapa-calor/x", {"datos": {}}, content_type="application/json")
    assert r.status_code == 403
    assert not EstadoApp.objects.exists()


def test_estado_demasiado_grande_se_rechaza(client, suite, crear_usuario):
    crear_usuario()
    ingresar(client)
    r = client.put(URL, {"datos": {"x": "a" * 70_000}}, content_type="application/json")
    assert r.status_code == 400


def test_borrar_estado(client, suite, crear_usuario):
    crear_usuario()
    ingresar(client)
    client.put(URL, {"datos": {"aprobadas": []}}, content_type="application/json")
    assert client.delete(URL).status_code == 204
    assert client.get(URL).json()["datos"] is None
