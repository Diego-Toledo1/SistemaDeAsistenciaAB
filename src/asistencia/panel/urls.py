from django.urls import URLPattern, path

from asistencia.panel import views

app_name = "panel"

urlpatterns: list[URLPattern] = [
    path("", views.inicio, name="inicio"),
    path("empleados/", views.empleados, name="empleados"),
    path("empleados/<int:pk>/", views.empleado, name="empleado"),
    path("asistencia/", views.asistencia, name="asistencia"),
]
