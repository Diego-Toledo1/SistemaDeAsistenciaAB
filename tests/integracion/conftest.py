"""Datos ficticios para pruebas de integración (nunca datos reales)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, time

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal.models import Empleado, Horario
from asistencia.registros.models import Checada


@pytest.fixture
def puesto(db: None) -> Puesto:
    zona = Zona.objects.create(nombre="Zona ficticia")
    ciudad = Ciudad.objects.create(zona=zona, nombre="Ciudad ficticia")
    servicio = Servicio.objects.create(ciudad=ciudad, nombre="Servicio ficticio")
    return Puesto.objects.create(
        servicio=servicio, nombre="Puesto 1", zona_horaria="America/Cancun"
    )


@pytest.fixture
def empresa(db: None) -> Empresa:
    return Empresa.objects.create(nombre="Empresa ficticia")


@pytest.fixture
def horario(db: None) -> Horario:
    return Horario.objects.create(nombre="Matutino", hora_entrada=time(7, 0), duracion_min=480)


@pytest.fixture
def empleado(puesto: Puesto, empresa: Empresa) -> Empleado:
    return Empleado.objects.create(
        nombre_completo="Persona Ficticia Uno",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
    )


@pytest.fixture
def dispositivo(puesto: Puesto) -> Dispositivo:
    return Dispositivo.objects.create(
        puesto=puesto,
        nombre="Celular 1",
        token_hash=hashlib.sha256(b"token-de-prueba").hexdigest(),
        activado_en=timezone.now(),
    )


@pytest.fixture
def admin(db: None) -> User:
    return User.objects.create_user(username="admin_prueba", password=None)


@pytest.fixture
def checada(empleado: Empleado, dispositivo: Dispositivo, puesto: Puesto) -> Checada:
    return Checada.objects.create(
        empleado=empleado,
        fuera_de_puesto=False,
        zona_horaria="America/Cancun",
        dispositivo=dispositivo,
        puesto=puesto,
        tipo="ENTRADA",
        fecha_local=date(2026, 11, 23),
        id_solicitud=uuid.uuid4(),
    )
