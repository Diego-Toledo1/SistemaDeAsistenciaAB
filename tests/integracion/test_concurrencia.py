"""Concurrencia real: hilos con su propia conexión y transacciones confirmadas.

Se usa una base clonada que se borra al final, porque las tablas de solo
inserción no dejan limpiar lo que aquí se confirma.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from threading import Barrier
from typing import Any
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.utils import timezone
from pytest_django import DjangoDbBlocker

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Estado, Puesto, Servicio
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import Dispositivo
from asistencia.seguridad import cuentas
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.limites import Intento, intentar
from asistencia.seguridad.models import ContrasenaTemporal

pytestmark = pytest.mark.integracion

HILOS = 6
SERVICIOS = "asistencia.dispositivos.servicios"


@pytest.fixture
def base_clonada(django_db_setup: None, django_db_blocker: DjangoDbBlocker) -> Iterator[None]:
    original = connection.settings_dict["NAME"]
    clon = f"{original}_concurrencia"
    q = connection.ops.quote_name
    with django_db_blocker.unblock():
        connection.close()
        with connection._nodb_cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS {q(clon)}")
            cursor.execute(f"CREATE DATABASE {q(clon)} TEMPLATE {q(original)}")
        connection.settings_dict["NAME"] = clon
        try:
            yield
        finally:
            connection.close()
            connection.settings_dict["NAME"] = original
            with connection._nodb_cursor() as cursor:
                cursor.execute(f"DROP DATABASE {q(clon)} WITH (FORCE)")


@pytest.fixture
def puesto_real(base_clonada: None) -> Puesto:
    estado = Estado.objects.create(clave="CON", nombre="Concurrencia")
    empresa = Empresa.objects.create(nombre="Empresa ficticia")
    servicio = Servicio.objects.create(empresa=empresa, nombre="Servicio ficticio")
    return Puesto.objects.create(
        estado=estado, servicio=servicio, nombre="Puesto", zona_horaria="America/Cancun"
    )


@pytest.fixture
def usuario(base_clonada: None) -> User:
    return User.objects.create_user(username="concurrente", password=None)


def _lento(real: Callable[..., Any]) -> Callable[..., Any]:
    """Pausa entre la lectura y la escritura, para que las peticiones choquen."""

    def funcion(*args: Any, **kwargs: Any) -> Any:
        time.sleep(0.15)
        return real(*args, **kwargs)

    return funcion


def _a_la_vez[T](tareas: Sequence[Callable[[], T]]) -> list[T | Exception]:
    barrera = Barrier(len(tareas))

    def correr(tarea: Callable[[], T]) -> T | Exception:
        try:
            barrera.wait(timeout=10)
            return tarea()
        except Exception as error:
            return error
        finally:
            connection.close()

    with ThreadPoolExecutor(len(tareas)) as hilos:
        return list(hilos.map(correr, tareas))


def test_dos_celulares_con_el_mismo_codigo(puesto_real: Puesto, usuario: User) -> None:
    codigo = servicios.generar_codigo(puesto_real, usuario).codigo
    with patch(f"{SERVICIOS}.secrets.token_urlsafe", _lento(secrets.token_urlsafe)):
        resultados = _a_la_vez([lambda: servicios.activar(codigo)] * HILOS)
    assert sum(isinstance(r, servicios.CelularActivado) for r in resultados) == 1
    assert sum(isinstance(r, servicios.CodigoInvalido) for r in resultados) == HILOS - 1
    assert Dispositivo.objects.count() == 1
    assert Bitacora.objects.filter(accion="CELULAR_ACTIVADO").count() == 1


def test_varios_codigos_a_la_vez_no_repiten_nombre(puesto_real: Puesto, usuario: User) -> None:
    codigos = [servicios.generar_codigo(puesto_real, usuario).codigo for _ in range(HILOS)]
    with patch(f"{SERVICIOS}._hash_token", _lento(servicios._hash_token)):
        resultados = _a_la_vez([partial(servicios.activar, c) for c in codigos])
    assert all(isinstance(r, servicios.CelularActivado) for r in resultados), resultados
    nombres = set(Dispositivo.objects.values_list("nombre", flat=True))
    assert nombres == {f"Celular {i + 1}" for i in range(HILOS)}


def test_revocar_a_la_vez_se_audita_una_vez(puesto_real: Puesto, usuario: User) -> None:
    d = servicios.activar(servicios.generar_codigo(puesto_real, usuario).codigo).dispositivo
    with patch(f"{SERVICIOS}.timezone.now", _lento(timezone.now)):
        resultados = _a_la_vez([lambda: servicios.revocar(d, usuario)] * HILOS)
    assert sorted(map(str, resultados)) == ["False"] * (HILOS - 1) + ["True"]
    assert Bitacora.objects.filter(accion="CELULAR_REVOCADO").count() == 1


def test_el_limite_no_se_rebasa_en_paralelo(base_clonada: None) -> None:
    with patch("asistencia.seguridad.limites.timedelta", _lento(timedelta)):
        resultados = _a_la_vez([lambda: intentar("admin_password", "a")] * 12)
    assert resultados.count(Intento.PERMITIDO) == 4
    assert resultados.count(Intento.ULTIMO) == 1
    assert resultados.count(Intento.BLOQUEADO) == 7


def test_respaldo_usado_a_la_vez_sirve_una_vez(usuario: User) -> None:
    codigo = sf.generar_respaldos(usuario, None)[0]
    with patch("asistencia.seguridad.segundo_factor.timezone.now", _lento(timezone.now)):
        resultados = _a_la_vez([lambda: sf.usar_respaldo(usuario, codigo, None)] * HILOS)
    assert resultados.count(True) == 1
    assert resultados.count(False) == HILOS - 1


def test_temporal_usada_a_la_vez_sirve_una_vez(usuario: User) -> None:
    ContrasenaTemporal.objects.create(
        usuario=usuario, hash_emitido=usuario.password, vence_en=timezone.now() + timedelta(hours=1)
    )
    with patch("asistencia.seguridad.cuentas.timezone.now", _lento(timezone.now)):
        resultados = _a_la_vez([lambda: cuentas.canjear_temporal(usuario, None)] * HILOS)
    assert resultados.count(None) == 1
    assert sum(isinstance(r, cuentas.TemporalInvalida) for r in resultados) == HILOS - 1
