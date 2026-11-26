"""Inventario de páginas que recorren las pruebas E2E.

Rutas relativas: las de la Suite cuelgan de suite_url y las del sitio público
de SIGA de sitio_url.
"""

SUITE = {
    "portal": "/index.html",
    "malla-portada": "/apps/malla/index.html",
    "malla-carrera": "/apps/malla/ver.html?c=civil-informatica",
    "horarios": "/apps/horarios/index.html",
    "convalidacion-portada": "/apps/convalidacion/index.html",
    "convalidacion-asistente": "/apps/convalidacion/convalidacion.html",
    "convalidacion-malla": "/apps/convalidacion/malla.html",
    "convalidacion-estado": "/apps/convalidacion/estado.html",
    "convalidacion-gestion": "/apps/convalidacion/gestion.html",
    "mapa-calor": "/mapa-calor/",
    "estres-malla": "/estres-malla/",
}

PUBLICAS = {
    "ingreso": "/core/ingresar/",
}

SITIO = {
    "sitio-inicio": "/",
    "demo-convalidaciones": "/demos/convalidaciones.html",
    "demo-demanda": "/demos/demanda.html",
    "demo-examenes": "/demos/examenes.html",
    "demo-horarios": "/demos/horarios.html",
    "demo-mapa-calor": "/demos/mapa-calor.html",
}
