"""Concurrencia real: hilos con su propia conexión y transacciones confirmadas.

Se usa una base clonada que se borra al final, porque las tablas de solo
inserción no dejan limpiar lo que aquí se confirma.
"""

from __future__ import annotations

import secrets
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import partial
from threading import Barrier
from typing import Any
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.utils import timezone
from pytest_django import DjangoDbBlocker

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.jornada import TipoChecada
from asistencia.personal import servicios as vacaciones
from asistencia.personal.models import CancelacionVacaciones, Empleado, Vacaciones
from asistencia.registros import servicios as checadas
from asistencia.registros.models import Checada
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
    # Nunca se clona (ni se usa de plantilla) una base que no sea la de pruebas.
    if not str(original).startswith("test_"):
        pytest.fail(
            f"La base {original!r} no es de pruebas. Corre también"
            " test_usa_la_base_de_pruebas para que pytest-django la prepare."
        )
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


@pytest.mark.django_db
def test_usa_la_base_de_pruebas() -> None:
    """pytest-django prepara la base de pruebas solo si alguna prueba la pide. Las
    de este archivo usan un clon y no la piden: esta la pide, así el archivo se
    puede correr solo."""
    assert str(connection.settings_dict["NAME"]).startswith("test_")


@pytest.fixture
def puesto_real(base_clonada: None) -> Puesto:
    zona = Zona.objects.create(nombre="Concurrencia")
    ciudad = Ciudad.objects.create(zona=zona, nombre="Ciudad ficticia")
    servicio = Servicio.objects.create(ciudad=ciudad, nombre="Servicio ficticio")
    return Puesto.objects.create(servicio=servicio, nombre="Puesto", zona_horaria="America/Cancun")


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
        resultados = _a_la_vez(
            [lambda: servicios.revocar(d.pk, "Celular perdido", usuario)] * HILOS
        )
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


def _celular(puesto: Puesto, usuario: User) -> Dispositivo:
    return servicios.activar(servicios.generar_codigo(puesto, usuario).codigo).dispositivo


@pytest.fixture
def empleado_real(puesto_real: Puesto) -> Empleado:
    empresa = Empresa.objects.create(nombre="Empresa ficticia")
    return Empleado.objects.create(
        nombre_completo="Persona Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto_real,
        fecha_alta=date(2026, 1, 1),
    )


def _checada(celular: Dispositivo, solicitud: uuid.UUID) -> Callable[[], Any]:
    ficha = checadas.identificar(celular, "persona ficticia").ficha
    return partial(checadas.registrar_checada, celular, ficha, TipoChecada.ENTRADA, solicitud)


def test_varios_celulares_checan_al_mismo_empleado(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    tareas = [_checada(_celular(puesto_real, usuario), uuid.uuid4()) for _ in range(HILOS)]
    with patch.object(Checada.objects, "create", _lento(Checada.objects.create)):
        resultados = _a_la_vez(tareas)
    assert Checada.objects.count() == 1
    rechazos = [r for r in resultados if isinstance(r, checadas.PantallaDesactualizada)]
    assert len(rechazos) == HILOS - 1, resultados


def test_doble_toque_con_la_misma_solicitud(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    tarea = _checada(_celular(puesto_real, usuario), uuid.uuid4())
    resultados = _a_la_vez([tarea] * HILOS)
    repetidas = [r.repetida for r in resultados if isinstance(r, checadas.ChecadaRegistrada)]
    assert sorted(repetidas) == [False] + [True] * (HILOS - 1), resultados
    assert Checada.objects.count() == 1


def test_misma_solicitud_para_dos_empleados_a_la_vez(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    Empleado.objects.create(
        nombre_completo="Otra Persona",
        tipo="GUARDIA",
        empresa=empleado_real.empresa,
        puesto=puesto_real,
        fecha_alta=date(2026, 1, 1),
    )
    solicitud = uuid.uuid4()
    a, b = _celular(puesto_real, usuario), _celular(puesto_real, usuario)
    ficha = checadas.identificar(b, "otra persona").ficha
    tareas: list[Callable[[], Any]] = [
        _checada(a, solicitud),
        partial(checadas.registrar_checada, b, ficha, TipoChecada.ENTRADA, solicitud),
    ]
    with patch.object(Checada.objects, "create", _lento(Checada.objects.create)):
        resultados = _a_la_vez(tareas)
    assert sum(isinstance(r, checadas.ChecadaRegistrada) for r in resultados) == 1
    assert sum(isinstance(r, checadas.SolicitudInvalida) for r in resultados) == 1, resultados


def test_revocar_y_checar_a_la_vez(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    """Si la revocación va primero, la checada que esperaba ya no entra."""
    celular = _celular(puesto_real, usuario)
    checar = _checada(celular, uuid.uuid4())

    def revocar() -> None:
        with transaction.atomic():
            servicios.revocar(celular.pk, "Celular perdido", usuario)
            time.sleep(0.4)  # la revocación sigue sin confirmarse

    def checar_despues() -> Any:
        time.sleep(0.1)
        return checar()

    tareas: list[Callable[[], Any]] = [revocar, checar_despues]
    resultados = _a_la_vez(tareas)
    assert isinstance(resultados[1], checadas.CelularNoValido), resultados
    assert not Checada.objects.exists()


def test_vacaciones_cruzadas_a_la_vez_solo_se_registra_una(
    usuario: User, empleado_real: Empleado
) -> None:
    tareas = [
        partial(
            vacaciones.registrar_vacaciones,
            empleado_real.pk,
            date(2026, 12, d),
            date(2026, 12, 20),
            usuario,
        )
        for d in range(1, HILOS + 1)
    ]
    with patch.object(Vacaciones.objects, "create", _lento(Vacaciones.objects.create)):
        resultados = _a_la_vez(tareas)
    assert Vacaciones.objects.count() == 1, resultados
    assert sum(isinstance(r, vacaciones.VacacionesInvalidas) for r in resultados) == HILOS - 1
    assert Bitacora.objects.filter(accion="VACACIONES_REGISTRADAS").count() == 1


def test_cancelar_vacaciones_a_la_vez_se_audita_una_vez(
    usuario: User, empleado_real: Empleado
) -> None:
    v = vacaciones.registrar_vacaciones(
        empleado_real.pk, date(2026, 12, 1), date(2026, 12, 5), usuario
    )
    crear = CancelacionVacaciones.objects.create
    with patch.object(CancelacionVacaciones.objects, "create", _lento(crear)):
        resultados = _a_la_vez([lambda: vacaciones.cancelar_vacaciones(v.pk, usuario)] * HILOS)
    rechazos = [r for r in resultados if isinstance(r, vacaciones.VacacionesYaCanceladas)]
    assert len(rechazos) == HILOS - 1, resultados
    assert Bitacora.objects.filter(accion="VACACIONES_CANCELADAS").count() == 1


def test_revisar_la_misma_incidencia_a_la_vez_guarda_una(
    usuario: User, empleado_real: Empleado
) -> None:
    from datetime import UTC, datetime
    from datetime import time as hora

    from asistencia.personal.models import AsignacionHorario, Horario
    from asistencia.registros import incidencias
    from asistencia.registros.models import RevisionIncidencia

    horario = Horario.objects.create(
        nombre="Concurrencia 7", hora_entrada=hora(7), duracion_min=480
    )
    AsignacionHorario.objects.create(
        empleado=empleado_real, horario=horario, vigente_desde=date(2026, 1, 1)
    )
    lunes, ahora = date(2026, 11, 23), datetime(2026, 11, 25, 21, tzinfo=UTC)  # falta el lunes
    tareas = [
        partial(
            incidencias.marcar_revisada,
            empleado_real.pk,
            lunes,
            "FALTA",
            f"Revisado por el hilo {n}",
            usuario,
            ahora,
        )
        for n in range(HILOS)
    ]
    crear = RevisionIncidencia.objects.create
    with patch.object(RevisionIncidencia.objects, "create", _lento(crear)):
        resultados = _a_la_vez(tareas)
    assert RevisionIncidencia.objects.count() == 1, resultados
    rechazos = [r for r in resultados if isinstance(r, incidencias.IncidenciaYaRevisada)]
    assert len(rechazos) == HILOS - 1, resultados
    assert Bitacora.objects.filter(accion="INCIDENCIA_REVISADA").count() == 1


def _con_permiso_de_duda(celular: Dispositivo) -> str:
    """Registra la entrada y devuelve la ficha de duda (D-063)."""
    _checada(celular, uuid.uuid4())()
    permiso = checadas.identificar(celular, "persona ficticia").duda
    assert permiso is not None
    return permiso.ficha


def test_dudas_a_la_vez_no_rebasan_el_limite(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    from asistencia.registros import dudas
    from asistencia.registros.models import MensajeDuda

    celular = _celular(puesto_real, usuario)
    ficha = _con_permiso_de_duda(celular)
    tareas = [
        partial(dudas.enviar_duda, celular, ficha, f"Duda del hilo {n}", uuid.uuid4())
        for n in range(HILOS)
    ]
    with patch.object(MensajeDuda.objects, "create", _lento(MensajeDuda.objects.create)):
        resultados = _a_la_vez(tareas)
    assert MensajeDuda.objects.count() == 3, resultados
    assert sum(isinstance(r, dudas.LimiteDeDudas) for r in resultados) == HILOS - 3, resultados


def test_la_misma_duda_a_la_vez_se_guarda_una(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    from asistencia.registros import dudas
    from asistencia.registros.models import MensajeDuda

    celular = _celular(puesto_real, usuario)
    tarea = partial(
        dudas.enviar_duda, celular, _con_permiso_de_duda(celular), "Doble toque", uuid.uuid4()
    )
    resultados = _a_la_vez([tarea] * HILOS)
    repetidas = [r.repetida for r in resultados if isinstance(r, dudas.DudaEnviada)]
    assert sorted(repetidas) == [False] + [True] * (HILOS - 1), resultados
    assert MensajeDuda.objects.count() == 1


def test_misma_solicitud_de_duda_para_dos_personas_a_la_vez(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    from asistencia.registros import dudas
    from asistencia.registros.models import MensajeDuda

    Empleado.objects.create(
        nombre_completo="Otra Persona",
        tipo="GUARDIA",
        empresa=empleado_real.empresa,
        puesto=puesto_real,
        fecha_alta=date(2026, 1, 1),
    )
    a, b = _celular(puesto_real, usuario), _celular(puesto_real, usuario)
    ficha_a = _con_permiso_de_duda(a)
    ficha_b = checadas.identificar(b, "otra persona").ficha
    checadas.registrar_checada(b, ficha_b, TipoChecada.ENTRADA, uuid.uuid4())
    permiso_b = checadas.identificar(b, "otra persona").duda
    assert permiso_b is not None
    solicitud = uuid.uuid4()
    tareas = [
        partial(dudas.enviar_duda, a, ficha_a, "Duda de una", solicitud),
        partial(dudas.enviar_duda, b, permiso_b.ficha, "Duda de otra", solicitud),
    ]
    with patch.object(MensajeDuda.objects, "create", _lento(MensajeDuda.objects.create)):
        resultados = _a_la_vez(tareas)
    assert sum(isinstance(r, dudas.DudaEnviada) for r in resultados) == 1, resultados
    assert sum(isinstance(r, checadas.SolicitudInvalida) for r in resultados) == 1, resultados
    assert MensajeDuda.objects.count() == 1


def test_atender_el_mismo_mensaje_a_la_vez_guarda_uno(
    puesto_real: Puesto, usuario: User, empleado_real: Empleado
) -> None:
    from asistencia.registros import dudas, mensajes
    from asistencia.registros.models import AtencionMensaje

    celular = _celular(puesto_real, usuario)
    enviada = dudas.enviar_duda(
        celular, _con_permiso_de_duda(celular), "Duda para atender", uuid.uuid4()
    )
    tareas = [
        partial(mensajes.marcar_atendido, enviada.mensaje.pk, f"Atendido por el hilo {n}", usuario)
        for n in range(HILOS)
    ]
    crear = AtencionMensaje.objects.create
    with patch.object(AtencionMensaje.objects, "create", _lento(crear)):
        resultados = _a_la_vez(tareas)
    assert AtencionMensaje.objects.count() == 1, resultados
    rechazos = [r for r in resultados if isinstance(r, mensajes.MensajeYaAtendido)]
    assert len(rechazos) == HILOS - 1, resultados
    assert Bitacora.objects.filter(accion="MENSAJE_ATENDIDO").count() == 1


def test_crear_el_mismo_lugar_a_la_vez_guarda_uno(puesto_real: Puesto) -> None:
    # Administradores distintos y el nombre escrito distinto: sin el candado,
    # la base solo frenaría los nombres idénticos ("Caseta Sur" y "caseta sur").
    from asistencia.catalogos import servicios as cat

    admins = [User.objects.create_user(username=f"cat_{n}", password=None) for n in range(HILOS)]
    nombres = ["Caseta Sur", "caseta sur", "CASETA SUR", "Caseta Súr", "caseta Sur", "Caseta SUR"]
    tareas = [
        partial(
            cat.crear,
            cat.NIVELES["puesto"],
            puesto_real.servicio_id,
            nombres[n],
            "America/Cancun",
            admins[n],
        )
        for n in range(HILOS)
    ]
    with patch.object(cat, "_repetido", _lento(cat._repetido)):
        resultados = _a_la_vez(tareas)
    hermanos = Puesto.objects.filter(servicio_id=puesto_real.servicio_id).exclude(pk=puesto_real.pk)
    assert hermanos.count() == 1, resultados
    rechazos = [r for r in resultados if isinstance(r, cat.CatalogoInvalido)]
    assert len(rechazos) == HILOS - 1, resultados
    assert Bitacora.objects.filter(accion="CATALOGO_CREADO").count() == 1


def test_alta_del_mismo_nombre_a_la_vez_guarda_una(puesto_real: Puesto) -> None:
    # Administradores distintos y el nombre escrito distinto: la base no lo frena
    # (no hay restricción única); solo el candado del servicio.
    from asistencia.personal import empleados as altas
    from asistencia.personal.models import MovimientoEmpleado

    empresa = Empresa.objects.create(nombre="Empresa de altas")
    admins = [User.objects.create_user(username=f"alta_{n}", password=None) for n in range(HILOS)]
    nombres = [
        "Rosa Martínez Luna",
        "rosa martinez luna",
        "ROSA MARTÍNEZ LUNA",
        "Rosa  Martinez Luna",
        "rosa Martínez luna",
        "Rosa MARTINEZ Luna",
    ]
    tareas = [
        partial(
            altas.dar_de_alta,
            altas.DatosAlta(
                altas.DatosPersona(nombres[n], "GUARDIA", "", None, "SIN_ESPECIFICAR"),
                empresa.pk,
                puesto_real.pk,
                None,
                altas.hoy(),
            ),
            admins[n],
        )
        for n in range(HILOS)
    ]
    with patch.object(altas, "nombre_repetido", _lento(altas.nombre_repetido)):
        resultados = _a_la_vez(tareas)
    assert Empleado.objects.filter(empresa=empresa).count() == 1, resultados
    rechazos = [r for r in resultados if isinstance(r, altas.DatosInvalidos)]
    assert len(rechazos) == HILOS - 1, resultados
    assert MovimientoEmpleado.objects.filter(tipo="ALTA").count() == 1


def test_deshacer_baja_y_alta_del_mismo_nombre_a_la_vez(puesto_real: Puesto) -> None:
    # D-118: deshacer una baja revisa el nombre con el mismo candado que el alta;
    # si no, quedarían dos personas activas con el mismo nombre.
    from asistencia.personal import empleados as altas

    empresa = Empresa.objects.create(nombre="Empresa de bajas")
    admins = [User.objects.create_user(username=f"baja_{n}", password=None) for n in range(2)]
    antigua = Empleado.objects.create(
        nombre_completo="Rosa Martínez Luna",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto_real,
        fecha_alta=date(2026, 1, 1),
        fecha_baja=date(2026, 2, 1),
    )
    tareas = [
        partial(altas.deshacer_baja, antigua.pk, "Regresa al servicio", admins[0]),
        partial(
            altas.dar_de_alta,
            altas.DatosAlta(
                altas.DatosPersona("rosa martinez luna", "GUARDIA", "", None, "SIN_ESPECIFICAR"),
                empresa.pk,
                puesto_real.pk,
                None,
                altas.hoy(),
            ),
            admins[1],
        ),
    ]
    with patch.object(altas, "nombre_repetido", _lento(altas.nombre_repetido)):
        resultados = _a_la_vez(tareas)
    activos = Empleado.objects.filter(empresa=empresa, fecha_baja__isnull=True).count()
    assert activos == 1, resultados
    assert sum(isinstance(r, altas.DatosInvalidos) for r in resultados) == 1, resultados
