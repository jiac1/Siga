"""Gestión de convalidaciones por la Dirección de Carrera, dentro de la Suite."""

import pytest
from tests.test_convalidaciones import API, postulante

from catalogo.models import Asignatura
from convalidaciones.models import Equivalencia, Item, Solicitud

pytestmark = pytest.mark.django_db
CLAVE = "Clave-Segura-2026"
G = API + "/gestion/solicitudes"


def ingresar(client, email):
    r = client.post("/core/api/v1/auth/login", {"email": email, "password": CLAVE}, content_type="application/json")
    assert r.status_code == 200


@pytest.fixture
def staff(client, suite, crear_usuario):
    crear_usuario(email="staff@unab.cl", rol="staff")
    ingresar(client, "staff@unab.cl")
    return client


def solicitud(client):
    """Registra una solicitud como postulante (sin sesión) y devuelve su folio."""
    from django.test import Client

    r = Client().post(API + "/solicitudes", postulante(), content_type="application/json")
    assert r.status_code == 201
    return r.json()["folio"]


def test_estudiante_y_anonimo_no_acceden_a_la_gestion(client, suite, crear_usuario):
    assert client.get(G).status_code in (401, 403)
    crear_usuario()
    ingresar(client, "estudiante@unab.cl")
    assert client.get(G).status_code == 403
    assert client.get(API + "/equivalencias?q=calculo").status_code == 403


def test_staff_de_otra_institucion_no_ve_solicitudes_de_unab(client, suite, crear_usuario):
    from identidad.models import Organizacion

    Organizacion.objects.create(nombre="Otra U", slug="otra", dominios_correo="otra.cl")
    crear_usuario(email="staff@otra.cl", rol="staff", org="otra")
    ingresar(client, "staff@otra.cl")
    assert client.get(G).status_code == 403


def test_flujo_completo_revisar_resolver_y_avisar(staff, mailoutbox):
    folio = solicitud(staff)
    bandeja = staff.get(G).json()
    assert bandeja["totales"]["recibida"] == 1 and bandeja["solicitudes"][0]["folio"] == folio

    det = staff.get(f"{G}/{folio}").json()
    assert len(det["items"]) == 3 and det["asignaturas_destino"]
    items = {i["asignatura_origen"]: i for i in det["items"]}
    calculo = items["Cálculo I para Ingeniería"]
    bd = items["Diseño de Bases de Datos"]
    senales = items["Procesamiento de Señales e Imágenes"]

    # aprobar eligiendo otra asignatura UNAB distinta de la sugerida
    otra = next(
        a for a in det["asignaturas_destino"] if not calculo["sugerida"] or a["id"] != calculo["sugerida"]["id"]
    )
    r = staff.post(
        f"{G}/{folio}/items/{calculo['id']}",
        {"decision": "aprobada", "asignatura_destino_final": otra["id"]},
        content_type="application/json",
    )
    assert r.status_code == 200 and r.json()["final"]["id"] == otra["id"]
    assert Solicitud.objects.get(folio=folio).estado == Solicitud.Estado.EN_REVISION

    # no se puede resolver con asignaturas pendientes
    r = staff.post(f"{G}/{folio}/resolver", {"estado": "resuelta"}, content_type="application/json")
    assert r.status_code == 400

    for it in (bd, senales):
        staff.post(f"{G}/{folio}/items/{it['id']}", {"decision": "rechazada"}, content_type="application/json")
    mailoutbox.clear()
    r = staff.post(
        f"{G}/{folio}/resolver",
        {"estado": "resuelta", "observaciones": "Presentar programa de Señales para segunda revisión."},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert len(mailoutbox) == 1 and folio in mailoutbox[0].subject
    assert otra["nombre"] in mailoutbox[0].body and "Señales" in mailoutbox[0].body

    # el postulante ve el resultado y las observaciones con folio + correo
    estado = staff.get(f"{API}/solicitudes/{folio}?correo=maria@example.com").json()
    assert estado["estado"] == "resuelta" and "segunda revisión" in estado["observaciones"]

    # una solicitud cerrada ya no admite cambios
    r = staff.post(f"{G}/{folio}/items/{bd['id']}", {"decision": "aprobada"}, content_type="application/json")
    assert r.status_code == 409
    r = staff.post(f"{G}/{folio}/resolver", {"estado": "descartada"}, content_type="application/json")
    assert r.status_code == 409


def test_gestion_solo_acepta_json(staff):
    folio = solicitud(staff)
    item = Item.objects.filter(solicitud__folio=folio).first()
    r = staff.post(f"{G}/{folio}/items/{item.pk}", {"decision": "rechazada"})  # formulario
    assert r.status_code == 415
    assert Item.objects.get(pk=item.pk).decision == Item.Decision.PENDIENTE


def test_aprobar_no_admite_asignatura_de_otra_carrera(staff):
    folio = solicitud(staff)
    item = Item.objects.filter(solicitud__folio=folio).first()
    ajena = (
        Asignatura.objects.filter(carrera__universidad__es_destino=True)
        .exclude(carrera__slug=item.solicitud.carrera_destino.slug)
        .first()
    )
    r = staff.post(
        f"{G}/{folio}/items/{item.pk}",
        {"decision": "aprobada", "asignatura_destino_final": ajena.pk},
        content_type="application/json",
    )
    assert r.status_code == 400


def test_decisiones_de_catalogo_quedan_como_precedente(staff):
    origen = Asignatura.objects.filter(carrera__slug="usach-civil-informatica").first()
    from django.test import Client

    datos = postulante(asignaturas=[{"nombre": origen.nombre, "asignatura_origen_id": origen.pk, "aprobada": True}])
    folio = Client().post(API + "/solicitudes", datos, content_type="application/json").json()["folio"]
    item = Item.objects.get(solicitud__folio=folio)
    destino = Asignatura.objects.filter(carrera=item.solicitud.carrera_destino).first()
    staff.post(
        f"{G}/{folio}/items/{item.pk}",
        {"decision": "aprobada", "asignatura_destino_final": destino.pk},
        content_type="application/json",
    )
    eq = Equivalencia.objects.get(origen=origen, destino=destino)
    assert eq.estado == Equivalencia.Estado.APROBADA and eq.decidida_por.email == "staff@unab.cl"
    assert folio in eq.nota


def test_buscar_en_la_base_por_codigo_muestra_precedente_o_sugerencia(staff):
    origen = Asignatura.objects.filter(carrera__universidad__es_destino=False).exclude(codigo="").first()
    destino_slug = "unab-ingenieria-civil-informatica"
    r = staff.get(f"{API}/equivalencias?q={origen.codigo}&carrera_destino={destino_slug}").json()
    fila = next(f for f in r["asignaturas"] if f["origen"]["id"] == origen.pk)
    assert fila["equivalencias"] == [] and fila["sugerencia"] is not None, "sin precedente: sugerencia del motor"

    destino = Asignatura.objects.filter(carrera__slug=destino_slug).first()
    r = staff.post(
        f"{API}/equivalencias/registrar",
        {"origen": origen.pk, "destino": destino.pk, "estado": "aprobada", "criterio": "Contenidos equivalentes (80%)"},
        content_type="application/json",
    )
    assert r.status_code == 201
    r = staff.get(f"{API}/equivalencias?q={origen.codigo}&carrera_destino={destino_slug}").json()
    fila = next(f for f in r["asignaturas"] if f["origen"]["id"] == origen.pk)
    assert fila["equivalencias"][0]["criterio"] == "Contenidos equivalentes (80%)"
    assert fila["sugerencia"] is None
