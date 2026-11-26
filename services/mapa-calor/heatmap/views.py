import base64
import io
import logging
import zipfile

import xlsxwriter

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone

from .procesador import procesar_archivo

TAMANO_MAXIMO = 20 * 1024 * 1024  # 20 MB
log = logging.getLogger(__name__)


def home(request):
    return render(request, 'heatmap/home.html')


def procesar(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Método no permitido'}, status=405)

    archivo = request.FILES.get('archivo')
    inventario = request.FILES.get('inventario') or None
    if not archivo:
        return render(request, 'heatmap/home.html', {'error': 'No se recibió ningún archivo.'})

    for f in filter(None, (archivo, inventario)):
        if not f.name.lower().endswith('.xlsx'):
            return render(request, 'heatmap/home.html', {'error': f'Solo se aceptan archivos .xlsx («{f.name}»).'})
        if f.size > TAMANO_MAXIMO:
            return render(request, 'heatmap/home.html', {'error': f'«{f.name}» supera el máximo de 20 MB.'})

    try:
        resultado = procesar_archivo(archivo, inventario)

        # El Excel generado viaja en la propia página (enlace data:) en vez de
        # guardarse en sesión: así el servicio no guarda estado y puede correr
        # en varias instancias detrás del balanceador de AWS sin sesiones
        # compartidas. (El prototipo usaba la sesión.)
        excel_b64 = base64.b64encode(resultado['excel_bytes'].read()).decode('ascii')
        nombre_excel = archivo.name[:-5] + '_heatmap.xlsx'

        context = {
            'heatmap_data':      resultado['heatmap_data'],
            'salas_libres_data': resultado['salas_libres_data'],
            'indice_data':       resultado['indice_data'],
            'stats':             resultado['stats'],
            'avisos':            resultado['avisos'],
            'ocupacion':         resultado['ocupacion'],
            'inventario_nombre': inventario.name if inventario else '',
            'en_suite':          settings.SUITE_MODE == 'suite',
            'meta_analisis':     {
                'archivo': archivo.name,
                'inventario': inventario.name if inventario else '',
                'generado': timezone.now().isoformat(timespec='seconds'),
                'ocupacion_global': resultado['stats']['ocupacion_global'],
            },
            'days':              resultado['days'],
            'nombre_archivo':    archivo.name,
            'excel_b64':         excel_b64,
            'excel_nombre':      nombre_excel,
        }
        return render(request, 'heatmap/resultados.html', context)

    except ValueError as e:
        return render(request, 'heatmap/home.html', {'error': str(e)})
    except zipfile.BadZipFile:
        return render(request, 'heatmap/home.html', {
            'error': 'El archivo no es un libro de Excel válido. Ábrelo en Excel y guárdalo de nuevo como .xlsx.'})
    except Exception:
        # El detalle técnico queda en el log del servicio, no en la pantalla del usuario.
        log.exception('Error inesperado al procesar %s', archivo.name)
        return render(request, 'heatmap/home.html', {
            'error': 'No pudimos procesar el archivo. Revisa que sea la planilla de programación '
                     'académica (con las columnas de sala, día y horario) e inténtalo de nuevo.'})


def descargar_excel(request):
    """Compatibilidad con enlaces antiguos: el Excel ahora se descarga desde la página de resultados."""
    excel_b64 = request.session.get('excel_data') if hasattr(request, 'session') else None
    if not excel_b64:
        return HttpResponse('El Excel se descarga directamente desde la página de resultados. '
                            'Procesa un archivo nuevamente.', status=410)
    response = HttpResponse(
        base64.b64decode(excel_b64),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{request.session.get("excel_nombre", "heatmap.xlsx")}"'
    return response


PLANTILLAS = {
    'programacion': (
        'plantilla_programacion.xlsx',
        'Programacion',
        ['CÓDIGO', 'NRC', 'HORARIO', 'TIPO ACTIVIDAD', 'NOMBRE PROFESOR', 'SALA', 'EDIFICIO', 'CAPACIDAD SALA',
         'VACANTES', 'INSCRITOS', 'NOMBRE ASIGNATURA'],
        [['CINF201', 1001, '.Lu 0830 - 1010', 'TEO', 'Docente de ejemplo', '301', 'A1', 40, 35, 30,
          'Estructuras de Datos'],
         ['CINF201', 1002, '.Ma 1020 - 1200', 'LAB', 'Docente de ejemplo', 'LAB-2', 'A2', 25, 25, 22,
          'Estructuras de Datos']],
    ),
    'inventario': (
        'plantilla_inventario_salas.xlsx',
        'Inventario',
        ['EDIFICIO', 'SALA', 'CAPACIDAD', 'TIPO SALA'],
        [['A1', '301', 40, 'Sala de clases'], ['A1', '302', 35, 'Sala de clases'], ['A2', 'LAB-2', 25, 'Laboratorio'],
         ['B1', 'AUD-1', 120, 'Auditorio']],
    ),
}


def plantilla(request, nombre):
    """Plantillas .xlsx con el formato que lee la app (generadas al vuelo)."""
    if nombre not in PLANTILLAS:
        return HttpResponse('Plantilla no encontrada.', status=404)
    archivo, hoja, columnas, ejemplo = PLANTILLAS[nombre]
    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {'in_memory': True})
    ws = wb.add_worksheet(hoja)
    negrita = wb.add_format({'bold': True, 'bg_color': '#E8EFE9', 'border': 1})
    for c, col in enumerate(columnas):
        ws.write(0, c, col, negrita)
        ws.set_column(c, c, max(12, len(col) + 4))
    for r, fila in enumerate(ejemplo, start=1):
        for c, v in enumerate(fila):
            ws.write(r, c, v)
    ws.freeze_panes(1, 0)
    wb.close()
    r = HttpResponse(buf.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    r['Content-Disposition'] = f'attachment; filename="{archivo}"'
    return r
