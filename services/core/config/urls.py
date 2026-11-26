"""Rutas del servicio core. Todo cuelga de URL_PREFIX (por defecto 'core/')."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView
from suite_sso.views import salud

from catalogo import views as catalogo
from convalidaciones import gestion
from convalidaciones import views as conval
from espacio.urls import api_urlpatterns as espacio_api
from horarios import views as horarios_views
from identidad.urls import api_urlpatterns as identidad_api

api_v1 = (
    identidad_api
    + espacio_api
    + [
        path("catalogo/universidades", catalogo.UniversidadesOrigenView.as_view(), name="api-universidades"),
        path("catalogo/unab", catalogo.CarrerasUnabView.as_view(), name="api-unab"),
        path("catalogo/carreras/<slug:slug>", catalogo.CarreraDetalleView.as_view(), name="api-carrera"),
        path("convalidaciones/sugerencias", conval.SugerenciasView.as_view(), name="api-sugerencias"),
        path("convalidaciones/solicitudes", conval.SolicitudesView.as_view(), name="api-solicitudes"),
        path(
            "convalidaciones/solicitudes/<str:folio>", conval.EstadoSolicitudView.as_view(), name="api-solicitud-estado"
        ),
        path("convalidaciones/gestion/solicitudes", gestion.BandejaView.as_view(), name="api-conval-bandeja"),
        path(
            "convalidaciones/gestion/solicitudes/<str:folio>",
            gestion.DetalleSolicitudView.as_view(),
            name="api-conval-detalle",
        ),
        path(
            "convalidaciones/gestion/solicitudes/<str:folio>/items/<int:item_id>",
            gestion.DecisionItemView.as_view(),
            name="api-conval-decision",
        ),
        path(
            "convalidaciones/gestion/solicitudes/<str:folio>/aceptar-sugeridas",
            gestion.AceptarSugeridasView.as_view(),
            name="api-conval-aceptar",
        ),
        path(
            "convalidaciones/gestion/solicitudes/<str:folio>/resolver",
            gestion.ResolverSolicitudView.as_view(),
            name="api-conval-resolver",
        ),
        path("convalidaciones/equivalencias", gestion.EquivalenciasView.as_view(), name="api-conval-equivalencias"),
        path(
            "convalidaciones/equivalencias/registrar",
            gestion.RegistrarEquivalenciaView.as_view(),
            name="api-conval-equivalencia-registrar",
        ),
        path("horarios/optimizar", horarios_views.OptimizarHorariosView.as_view(), name="api-horarios-optimizar"),
        path(
            "horarios/campus/planificar",
            horarios_views.PlanificarCampusView.as_view(),
            name="api-horarios-campus-planificar",
        ),
        path(
            "horarios/campus/trabajos/<uuid:trabajo_id>",
            horarios_views.EstadoPlanificacionCampusView.as_view(),
            name="api-horarios-campus-trabajo",
        ),
        path("esquema", SpectacularAPIView.as_view(), name="api-esquema"),
        path("docs", SpectacularRedocView.as_view(url_name="api-esquema"), name="api-docs"),
    ]
)

rutas = [
    path("", include("identidad.urls")),
    path("salud/", salud, name="salud"),
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]

urlpatterns = [path(settings.URL_PREFIX, include(rutas))]
