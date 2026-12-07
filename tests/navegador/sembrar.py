"""Datos inventados para la prueba de navegador. Corre en la base temporal."""

import os
from datetime import date

import django

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona  # noqa: E402
from asistencia.dispositivos.servicios import generar_codigo  # noqa: E402
from asistencia.personal.models import Empleado  # noqa: E402

if not str(settings.DATABASES["default"]["NAME"]).endswith("_navegador"):
    raise SystemExit("Solo se siembra en la base temporal de navegador.")

zona = Zona.objects.create(nombre="Zona de prueba")
ciudad = Ciudad.objects.create(zona=zona, nombre="Ciudad de prueba")
empresa = Empresa.objects.create(nombre="Empresa ficticia")
# Mismo puesto, otra empresa (D-078); el signo prueba que el título no es HTML.
otra = Empresa.objects.create(nombre="Shalom & Hijos")
servicio = Servicio.objects.create(ciudad=ciudad, nombre="Vigilancia")
puestos = [
    Puesto.objects.create(servicio=servicio, nombre=nombre, zona_horaria="America/Mexico_City")
    for nombre in ("Caseta Norte", "Caseta Sur")
]
for nombre, puesto in (
    ("Rosa Martínez Luna", puestos[0]),
    ("José Guadalupe Hernández de la Cruz", puestos[0]),
    ("Carmen Núñez Ríos", puestos[0]),
    ("Pedro Solís Vega", puestos[0]),
    ("Juan Pérez López", puestos[0]),
    ("Juan Pérez López", puestos[1]),
    ("Ana Gómez Gómez", puestos[0]),
    ("Ana Gómez Gómez", puestos[0]),
):
    Empleado.objects.create(
        nombre_completo=nombre,
        tipo="GUARDIA",
        empresa=otra if nombre == "Carmen Núñez Ríos" else empresa,
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
    )
usuario = User.objects.create_user(os.environ.get("USUARIO_PRUEBA", "navegador"))
print(generar_codigo(puestos[0], usuario).codigo)
