from django.urls import URLPattern, path

from asistencia.panel import (
    acciones,
    catalogos,
    celulares,
    faltas,
    horarios,
    incidencias,
    mensajes,
    personal,
    views,
)

app_name = "panel"

urlpatterns: list[URLPattern] = [
    path("", views.inicio, name="inicio"),
    path("empleados/", views.empleados, name="empleados"),
    path("empleados/<int:pk>/", views.empleado, name="empleado"),
    path("empleados/alta/", personal.alta, name="alta"),
    path("empleados/<int:pk>/datos/", personal.datos, name="datos"),
    path("empleados/<int:pk>/baja/", personal.baja, name="baja"),
    path("empleados/<int:pk>/deshacer-baja/", personal.deshacer_baja, name="deshacer_baja"),
    path("empleados/<int:pk>/puesto/", personal.puesto, name="cambiar_puesto"),
    path("asistencia/", views.asistencia, name="asistencia"),
    path("empleados/<int:pk>/falta/", faltas.falta, name="falta"),
    path("empleados/<int:pk>/horario/", horarios.asignar, name="asignar_horario"),
    path("horarios/", horarios.lista, name="horarios"),
    path("celulares/", celulares.lista, name="celulares"),
    path("celulares/codigo/", celulares.codigo, name="celular_codigo"),
    path("celulares/<str:pk>/<str:accion>/", celulares.accion, name="celular_accion"),
    path("horarios/nuevo/", horarios.nuevo, name="horario_nuevo"),
    path("horarios/<int:pk>/", horarios.cambiar, name="horario_cambiar"),
    path("horarios/<int:pk>/estado/", horarios.estado, name="horario_estado"),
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
    path("catalogos/", catalogos.lista, name="catalogos"),
    path("catalogos/nuevo/", catalogos.nuevo, name="catalogo_nuevo"),
    path("catalogos/<str:nivel>/<int:pk>/", catalogos.cambiar, name="catalogo_cambiar"),
    path("catalogos/<str:nivel>/<int:pk>/estado/", catalogos.estado, name="catalogo_estado"),
]
