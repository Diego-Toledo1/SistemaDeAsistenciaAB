from django.urls import URLPattern, URLResolver, include, path

from asistencia.celular import pwa, views

app_name = "celular"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", views.inicio, name="inicio"),
    path("activar/", views.activar, name="activar"),
    path("manifest.webmanifest", pwa.manifiesto, name="manifiesto"),
    path("sw.js", pwa.trabajador, name="trabajador"),
    path("sin-conexion/", pwa.sin_conexion, name="sin_conexion"),
    path("no-disponible/", pwa.no_disponible, name="no_disponible"),
    path("api/", include("asistencia.celular.api")),
]
