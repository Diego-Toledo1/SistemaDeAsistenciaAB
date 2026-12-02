from django.urls import URLPattern, path

from asistencia.panel import views

app_name = "panel"

urlpatterns: list[URLPattern] = [
    path("", views.inicio, name="inicio"),
]
