from django.urls import path

from . import views

api_urlpatterns = [
    path("espacio/recientes", views.RecientesView.as_view(), name="api-espacio-recientes"),
    path("espacio/estado/<slug:modulo>", views.EstadosModuloView.as_view(), name="api-espacio-estados"),
    path("espacio/estado/<slug:modulo>/<slug:clave>", views.EstadoView.as_view(), name="api-espacio-estado"),
]
