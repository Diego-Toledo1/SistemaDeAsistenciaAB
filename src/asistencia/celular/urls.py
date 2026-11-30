from django.urls import URLPattern, URLResolver, include, path

from asistencia.celular import views

app_name = "celular"

urlpatterns: list[URLPattern | URLResolver] = [
    path("", views.inicio, name="inicio"),
    path("activar/", views.activar, name="activar"),
    path("api/", include("asistencia.celular.api")),
]
