"""malla/views.py"""
import io
import json
import logging
import re
from pathlib import Path

from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .models import Carrera, Asignatura, AnalisisMalla
from .engine import FormatoInvalido, procesar, generar_html, malla_desde_catalogo

logger = logging.getLogger(__name__)
_RE_PERIODO = re.compile(r"^[0-9A-Za-z-]{4,10}$")
_RE_SLUG = re.compile(r"^[a-z0-9-]{1,60}$")


# ── Decorador: la organización del usuario debe estar activa ───────
def org_required(view_func):
    from functools import wraps
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.organization:
            messages.error(request, "Tu cuenta no está asociada a ninguna institución.")
            return redirect("accounts:login")
        if not request.user.organization.activa:
            return render(request, "malla/inactiva.html", status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


# ── Vistas principales ─────────────────────────────────────────────
@login_required
@org_required
def dashboard(request):
    """Listado de carreras y últimos análisis de la organización."""
    org      = request.user.organization
    carreras = Carrera.objects.filter(organization=org, activa=True)\
                              .prefetch_related("analisis")
    # Último análisis por carrera
    ultimos = {}
    for c in carreras:
        ul = c.analisis.filter(estado=AnalisisMalla.Estado.LISTO).first()
        ultimos[c.pk] = ul

    return render(request, "malla/dashboard.html", {
        "carreras": carreras,
        "ultimos":  ultimos,
        "org":      org,
    })


@login_required
@org_required
def carrera_detail(request, pk):
    """Detalle de una carrera: lista de análisis."""
    org     = request.user.organization
    carrera = get_object_or_404(Carrera, pk=pk, organization=org)
    analisis = carrera.analisis.all()
    return render(request, "malla/carrera_detail.html", {
        "carrera": carrera,
        "analisis": analisis,
    })


@login_required
@org_required
def subir_excel(request, carrera_pk):
    """Formulario de subida de Excel + procesamiento."""
    org     = request.user.organization
    carrera = get_object_or_404(Carrera, pk=carrera_pk, organization=org)

    if not request.user.puede_subir:
        messages.error(request, "No tienes permisos para subir archivos.")
        return redirect("malla:carrera_detail", pk=carrera_pk)

    if request.method == "POST":
        archivo_malla = request.FILES.get("archivo_malla")
        archivo_actas = request.FILES.get("archivo_actas")
        periodo       = request.POST.get("periodo", "").strip()
        malla_slug    = request.POST.get("malla_slug", "").strip()

        # La malla puede venir de un archivo subido O del catálogo
        # compartido de la Suite (malla_slug) — exactamente una de las dos.
        df_malla_catalogo = None
        if malla_slug and not archivo_malla:
            try:
                if not _RE_SLUG.match(malla_slug):
                    raise ValueError(malla_slug)
                cat_path = Path(settings.BASE_DIR) / "static" / "mallas" / f"{malla_slug}.json"
                cursos = json.loads(cat_path.read_text(encoding="utf-8"))["cursos"]
                df_malla_catalogo = malla_desde_catalogo(cursos)
            except Exception:
                messages.error(request, "No se pudo cargar la malla elegida del catálogo.")
                return render(request, "malla/subir.html", {"carrera": carrera})

        # Validaciones básicas
        errores = []
        if not archivo_malla and not malla_slug:
            errores.append("Falta la malla: sube un archivo o elige una existente.")
        if not archivo_actas:
            errores.append("Falta el archivo de actas.")
        for nombre, archivo in (("malla", archivo_malla), ("actas", archivo_actas)):
            if archivo and not archivo.name.lower().endswith(".xlsx"):
                errores.append(f"El archivo de {nombre} debe ser un Excel .xlsx (llegó «{archivo.name}»).")
        if not periodo:
            errores.append("Falta el período (ej: 202510).")
        elif not _RE_PERIODO.match(periodo):
            errores.append("El período debe tener entre 4 y 10 letras, números o guiones (ej: 202510).")
        if errores:
            for e in errores:
                messages.error(request, e)
            return render(request, "malla/subir.html",
                          {"carrera": carrera, "errores": errores})

        # Crear registro de análisis
        analisis = AnalisisMalla.objects.create(
            carrera       = carrera,
            creado_por    = request.user,
            periodo       = periodo,
            estado        = AnalisisMalla.Estado.PROCESANDO,
            archivo_malla = archivo_malla,
            archivo_actas = archivo_actas,
            malla_catalogo_slug = malla_slug if df_malla_catalogo is not None else "",
        )

        # Procesar
        try:
            resultado = procesar(
                analisis.archivo_malla.path if analisis.archivo_malla else None,
                analisis.archivo_actas.path,
                df_malla=df_malla_catalogo,
                umbral_critico=carrera.umbral_naranjo,
            )
            html = generar_html(resultado, carrera, periodo)

            analisis.html_resultado = html
            analisis.n_asignaturas  = resultado["n_asignaturas"]
            analisis.n_con_datos    = resultado["n_con_datos"]
            analisis.n_criticas     = resultado["n_criticas"]
            analisis.pct_promedio   = resultado["pct_promedio"]
            analisis.estado         = AnalisisMalla.Estado.LISTO
            analisis.save()

            # Actualizar asignaturas en BD (opcional, para reportes futuros)
            _actualizar_asignaturas(carrera, resultado["df"])

            messages.success(request,
                f"✓ Análisis generado: {resultado['n_asignaturas']} asignaturas, "
                f"{resultado['n_con_datos']} con datos reales.")
            return redirect("malla:ver_analisis", pk=analisis.pk)

        except Exception as exc:
            # Los errores de formato traen un mensaje pensado para el usuario; el resto se registra
            # y se muestra un mensaje genérico (sin detalles técnicos).
            if isinstance(exc, FormatoInvalido):
                mensaje = str(exc)
            else:
                logger.exception("Error al procesar el análisis %s", analisis.pk)
                mensaje = ("No se pudo procesar los archivos. Revisa que sigan el formato de las plantillas "
                           "e inténtalo de nuevo.")
            analisis.estado        = AnalisisMalla.Estado.ERROR
            analisis.mensaje_error = mensaje
            analisis.save()
            messages.error(request, mensaje)
            return render(request, "malla/subir.html", {"carrera": carrera})

    return render(request, "malla/subir.html", {"carrera": carrera})


@login_required
@org_required
def ver_analisis(request, pk):
    """Muestra el dashboard HTML embebido en un iframe o inline."""
    org      = request.user.organization
    analisis = get_object_or_404(
        AnalisisMalla,
        pk=pk,
        carrera__organization=org,
        estado=AnalisisMalla.Estado.LISTO,
    )
    return render(request, "malla/ver_analisis.html", {"analisis": analisis})


@login_required
@org_required
def descargar_html(request, pk):
    """Descarga el HTML del análisis."""
    org      = request.user.organization
    analisis = get_object_or_404(
        AnalisisMalla, pk=pk,
        carrera__organization=org,
        estado=AnalisisMalla.Estado.LISTO,
    )
    filename = (f"dashboard_{analisis.carrera.codigo}_"
                f"{analisis.periodo}.html")
    response = HttpResponse(analisis.html_resultado,
                            content_type="text/html; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
@org_required
def api_stats(request, pk):
    """Endpoint JSON con estadísticas del análisis (para integración)."""
    org      = request.user.organization
    analisis = get_object_or_404(
        AnalisisMalla, pk=pk, carrera__organization=org
    )
    return JsonResponse({
        "id":             analisis.pk,
        "carrera":        analisis.carrera.nombre,
        "periodo":        analisis.periodo,
        "estado":         analisis.estado,
        "n_asignaturas":  analisis.n_asignaturas,
        "n_con_datos":    analisis.n_con_datos,
        "n_criticas":     analisis.n_criticas,
        "pct_promedio":   analisis.pct_promedio,
        "creado_en":      analisis.creado_en.isoformat(),
    })


PLANTILLAS = {
    "malla": (
        "plantilla_malla.xlsx", "Malla",
        ["Semestre", "Código", "Asignatura", "Créditos", "Prerrequisitos", "Área"],
        [[1, "MAT101", "Cálculo I", 6, "—", "Cs. Básicas"],
         [1, "INF101", "Introducción a la Programación", 6, "—", "Computación"],
         [2, "MAT201", "Cálculo II", 6, "MAT101", "Cs. Básicas"],
         [2, "INF201", "Estructuras de Datos", 6, "INF101", "Computación"],
         [3, "INF301", "Algoritmos", 6, "INF201, MAT201", "Computación"]],
    ),
    "actas": (
        "plantilla_actas.xlsx", "Actas",
        ["Código", "Asignatura", "%reprobación 202510", "%reprobación 202410"],
        [["MAT101", "Cálculo I", 38, 42], ["INF101", "Introducción a la Programación", 12, 15],
         ["MAT201", "Cálculo II", 30, 34], ["INF201", "Estructuras de Datos", 22, ""],
         ["INF301", "Algoritmos", 27, 25]],
    ),
}


@login_required
@org_required
def plantilla(request, nombre):
    """Plantillas .xlsx con el formato que lee el motor (generadas al vuelo)."""
    if nombre not in PLANTILLAS:
        raise Http404("Plantilla no encontrada.")
    archivo, hoja, columnas, ejemplo = PLANTILLAS[nombre]
    wb = Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(columnas)
    for celda in ws[1]:
        celda.font = Font(bold=True)
        celda.fill = PatternFill("solid", fgColor="E7F1EC")
    for fila in ejemplo:
        ws.append(fila)
    for i, col in enumerate(columnas, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(12, len(col) + 6)
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    response = HttpResponse(buf.getvalue(),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{archivo}"'
    return response


# ── Helper ─────────────────────────────────────────────────────────
def _actualizar_asignaturas(carrera, df):
    """Sincroniza las asignaturas de la BD con los datos del Excel."""
    Asignatura.objects.filter(carrera=carrera).delete()
    Asignatura.objects.bulk_create([
        Asignatura(
            carrera        = carrera,
            codigo         = r.codigo,
            nombre         = r.nombre,
            semestre       = r.semestre,
            fila           = r.fila,
            area           = r.area,
            creditos       = r.creditos,
            prerrequisitos = r.prerrequisitos,
        )
        for r in df.itertuples()
    ])
