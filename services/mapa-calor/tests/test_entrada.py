"""Entrada flexible: la misma programación que Horarios, inventario de salas y plantillas."""

import io
from pathlib import Path

import openpyxl
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from heatmap.procesador import nombre_hoja, procesar_archivo

RAIZ = Path(__file__).resolve().parents[3]
HORARIOS = RAIZ / "services/portal/apps/horarios/ejemplos/horarios_prueba.xlsx"


def libro(hojas: dict) -> io.BytesIO:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for nombre, filas in hojas.items():
        ws = wb.create_sheet(nombre)
        for f in filas:
            ws.append(f)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


PROG = [
    ["Programación Académica 2026"],
    [],
    ["CÓDIGO", "NRC", "HORARIO", "SALA", "EDIFICIO", "CAPACIDAD SALA"],
    ["A", 1, ".Lu 0830 - 1010", "301", "A1", 40],
    ["B", 2, ".Ma 0830 - 1010", "S/N 1", "A1", 20],
]


def test_lee_la_programacion_del_generador_de_horarios():
    r = procesar_archivo(HORARIOS.open("rb"))
    assert r["stats"]["total_salas"] == 6
    assert any("fila 3" in a for a in r["avisos"])


def test_encabezado_en_cualquier_fila_y_sin_tildes():
    r = procesar_archivo(libro({"Hoja1": PROG}))
    salas = {s["k"]: s for s in r["ocupacion"]["salas"]}
    assert salas["A1-301"]["c"] == 40
    assert salas["A1-301"]["o"][0] == 0b11  # lunes, módulos 1 y 2


def test_inventario_en_otra_hoja_agrega_salas_sin_clases():
    inv = [["EDIFICIO", "SALA", "CAPACIDAD", "TIPO SALA"], ["A1", "301", 45, "Clases"], ["B2", "AUD", 120, "Auditorio"]]
    r = procesar_archivo(libro({"Programacion": PROG, "Inventario": inv}))
    salas = {s["k"]: s for s in r["ocupacion"]["salas"]}
    assert salas["B2-AUD"]["o"] == [0] * 6 and salas["B2-AUD"]["c"] == 120 and salas["B2-AUD"]["t"] == "Auditorio"
    assert salas["A1-301"]["c"] == 45, "el inventario corrige la capacidad"
    assert r["stats"]["con_inventario"] and any("no aparecen en la programación" in a for a in r["avisos"])


def test_inventario_en_archivo_aparte():
    inv = libro({"Salas": [["Edificio", "Sala", "Capacidad"], ["C3", "101", 30]]})
    r = procesar_archivo(libro({"P": PROG}), inv)
    assert "C3-101" in {s["k"] for s in r["ocupacion"]["salas"]}


def test_sin_tabla_de_programacion_explica_que_falta():
    with pytest.raises(ValueError, match="Horario, Edificio y Sala"):
        procesar_archivo(libro({"X": [["Nombre", "Edad"], ["a", 1]]}))


def test_nombres_de_hoja_validos_y_unicos():
    usados = set()
    a = nombre_hoja("A1-S/N:1*[x]", usados)
    assert not set(a) & set("\\/*?:[]")
    largo = "Edificio Central de Ingeniería-Sala 1"
    b, c = nombre_hoja(largo, usados), nombre_hoja(largo, usados)
    assert len(b) <= 31 and len(c) <= 31 and b != c
    # Una sala con "/" en el nombre ya no rompe la generación del Excel
    r = procesar_archivo(libro({"P": PROG}))
    nombres = openpyxl.load_workbook(r["excel_bytes"]).sheetnames
    assert len(nombres) == 3 + r["stats"]["total_salas"]


@pytest.mark.parametrize("nombre", ["programacion", "inventario"])
def test_plantillas_se_descargan(nombre):
    r = Client().get(f"/plantillas/{nombre}.xlsx")
    assert r.status_code == 200 and r["Content-Disposition"].endswith('.xlsx"')
    assert openpyxl.load_workbook(io.BytesIO(r.content)).active.max_row >= 2


def test_plantillas_juntas_se_procesan():
    c = Client()
    prog = c.get("/plantillas/programacion.xlsx").content
    inv = c.get("/plantillas/inventario.xlsx").content
    r = c.post(
        "/procesar/",
        {"archivo": SimpleUploadedFile("p.xlsx", prog), "inventario": SimpleUploadedFile("i.xlsx", inv)},
    )
    html = r.content.decode()
    assert r.status_code == 200 and "Inventario de salas: 4 salas." in html
    assert 'id="ocupacion-datos"' in html and 'id="filtro-cap"' in html
