from django.urls import URLPattern, path

from asistencia.panel import acciones, incidencias, mensajes, views

app_name = "panel"

urlpatterns: list[URLPattern] = [
    path("", views.inicio, name="inicio"),
    path("empleados/", views.empleados, name="empleados"),
    path("empleados/<int:pk>/", views.empleado, name="empleado"),
    path("asistencia/", views.asistencia, name="asistencia"),
    path("empleados/<int:pk>/vacaciones/", acciones.vacaciones, name="vacaciones"),
    path(
        "empleados/<int:pk>/vacaciones/<uuid:vid>/cancelar/",
        acciones.cancelar,
        name="cancelar_vacaciones",
    ),
    path("empleados/<int:pk>/corregir/", acciones.corregir, name="corregir"),
    path("manual/", acciones.manual, name="manual"),
    path("incidencias/", incidencias.lista, name="incidencias"),
    path("incidencias/revisar/", incidencias.revisar, name="revisar_incidencia"),
    path("mensajes/", mensajes.lista, name="mensajes"),
    path("mensajes/atender/", mensajes.atender, name="atender_mensaje"),
]
