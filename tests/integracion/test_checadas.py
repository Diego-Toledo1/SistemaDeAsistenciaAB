"""Identificación y registro de checadas desde el celular (P-015, parte 3)."""

from __future__ import annotations

import logging
import time
import traceback
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from importlib import import_module
from typing import Any
from unittest.mock import patch

import pytest
from django.apps import apps
from django.contrib.auth.models import User
from django.core import signing
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto, Servicio
from asistencia.configuracion.models import ConfiguracionReglas, SinConfiguracion
from asistencia.dispositivos import servicios as celulares
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.dominio.reglas import ReglasInvalidas
from asistencia.personal.models import Empleado
from asistencia.registros import servicios
from asistencia.registros.models import Checada

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

SERVICIO = "Servicio ficticio / Ciudad ficticia, Zona ficticia"
NOMBRE = "persona ficticia uno"
E, SC, RC, S = SECUENCIA
# Mediodía del lunes 30 en Cancún (UTC-5).
MEDIODIA = datetime(2026, 11, 30, 17, 0, tzinfo=UTC)


def _a_las(momento: datetime):  # type: ignore[no-untyped-def]
    return patch("asistencia.registros.servicios.timezone.now", return_value=momento)


def _ficha(dispositivo: Dispositivo, nombre: str = NOMBRE) -> str:
    return servicios.identificar(dispositivo, nombre).ficha


def _checar(
    dispositivo: Dispositivo, tipo: TipoChecada, nombre: str = NOMBRE
) -> servicios.ChecadaRegistrada:
    return servicios.registrar_checada(dispositivo, _ficha(dispositivo, nombre), tipo, uuid.uuid4())


class Reloj:
    """Hora fija: a ciertas horas Cancún y Tijuana están en fechas distintas."""

    def __init__(self) -> None:
        self.ahora = MEDIODIA

    def avanzar(self, minutos: float = 5) -> None:
        self.ahora += timedelta(minutes=minutos)


@pytest.fixture(autouse=True)
def reloj() -> Iterator[Reloj]:
    r = Reloj()
    with patch("asistencia.registros.servicios.timezone.now", lambda: r.ahora):
        yield r


@pytest.fixture
def otro_puesto(puesto: Puesto) -> Puesto:
    return Puesto.objects.create(
        servicio=puesto.servicio,
        nombre="Puesto 2",
        zona_horaria="America/Tijuana",
    )


@pytest.fixture
def otro_celular(otro_puesto: Puesto, admin: User) -> Dispositivo:
    return celulares.activar(celulares.generar_codigo(otro_puesto, admin).codigo).dispositivo


# --- Identificar ---------------------------------------------------------------


@pytest.mark.parametrize("texto", [NOMBRE, "  UNO,  Fictícia persona ", "Persona Ficticia Uno"])
def test_identificar(empleado: Empleado, dispositivo: Dispositivo, texto: str) -> None:
    r = servicios.identificar(dispositivo, texto)
    assert (r.nombre, r.siguiente) == ("Persona Ficticia Uno", E)


@pytest.mark.parametrize(
    "texto", ["", "   ", "...", "persona ficticia", "persona", "\x00", "x" * 5000]
)
def test_no_encontrado(empleado: Empleado, dispositivo: Dispositivo, texto: str) -> None:
    with pytest.raises(servicios.NombreNoEncontrado):
        servicios.identificar(dispositivo, texto)


@pytest.mark.parametrize(
    ("alta", "baja", "activo"),
    [
        (date(2026, 11, 30), None, True),
        (date(2026, 12, 1), None, False),
        (date(2026, 1, 1), date(2026, 11, 30), True),  # el día de la baja todavía cuenta
        (date(2026, 1, 1), date(2026, 11, 29), False),
    ],
)
def test_solo_empleados_activos(
    empleado: Empleado, dispositivo: Dispositivo, alta: date, baja: date | None, activo: bool
) -> None:
    Empleado.objects.update(fecha_alta=alta, fecha_baja=baja)
    with _a_las(MEDIODIA):
        if activo:
            assert servicios.identificar(dispositivo, NOMBRE)
        else:
            with pytest.raises(servicios.NombreNoEncontrado):
                servicios.identificar(dispositivo, NOMBRE)


def _homonimo(puesto: Puesto) -> Empleado:
    return Empleado.objects.create(
        nombre_completo="Uno Persona Ficticia",
        tipo="LIMPIEZA",
        empresa=Empresa.objects.get(),
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
    )


def test_homonimos_se_desempatan_por_puesto(
    empleado: Empleado, dispositivo: Dispositivo, otro_puesto: Puesto, otro_celular: Dispositivo
) -> None:
    otro = _homonimo(otro_puesto)
    assert servicios.identificar(dispositivo, NOMBRE).nombre == empleado.nombre_completo
    assert servicios.identificar(otro_celular, NOMBRE).nombre == otro.nombre_completo


def test_homonimos_del_mismo_puesto(empleado: Empleado, dispositivo: Dispositivo) -> None:
    _homonimo(empleado.puesto)
    for _ in range(22):  # no gasta el límite de nombres
        with pytest.raises(servicios.NombreHomonimo):
            servicios.identificar(dispositivo, NOMBRE)
    assert not Checada.objects.exists()


# --- Límite de nombres -----------------------------------------------------------


def _fallar(dispositivo: Dispositivo, veces: int) -> None:
    for _ in range(veces):
        with pytest.raises(servicios.NombreNoEncontrado):
            servicios.identificar(dispositivo, "nadie con este nombre")


def test_limite_de_nombres_por_celular(
    empleado: Empleado,
    dispositivo: Dispositivo,
    otro_celular: Dispositivo,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _fallar(dispositivo, 20)
    with pytest.raises(servicios.DemasiadosIntentos):
        servicios.identificar(dispositivo, NOMBRE)
    assert servicios.identificar(otro_celular, NOMBRE)
    b = Bitacora.objects.get(accion="ACCESO_BLOQUEADO")
    assert (b.objeto_id, b.detalle) == (str(dispositivo.pk), {"ambito": "nombre"})
    assert caplog.text.count("Nombre no encontrado") == 20
    volcado = caplog.text + str(list(Bitacora.objects.values()))
    assert "nadie con este nombre" not in volcado


def test_acertar_no_gasta_ni_perdona(empleado: Empleado, dispositivo: Dispositivo) -> None:
    for _ in range(25):
        servicios.identificar(dispositivo, NOMBRE)
    _fallar(dispositivo, 19)
    servicios.identificar(dispositivo, NOMBRE)
    _fallar(dispositivo, 1)
    with pytest.raises(servicios.DemasiadosIntentos):
        servicios.identificar(dispositivo, NOMBRE)


def test_el_limite_se_libera_a_los_2_minutos(
    empleado: Empleado, dispositivo: Dispositivo, reloj: Reloj
) -> None:
    _fallar(dispositivo, 20)
    reloj.avanzar(1.99)
    with pytest.raises(servicios.DemasiadosIntentos):
        servicios.identificar(dispositivo, NOMBRE)
    reloj.avanzar(0.01)
    assert servicios.identificar(dispositivo, NOMBRE)


# --- Registrar -------------------------------------------------------------------


def test_jornada_completa(empleado: Empleado, dispositivo: Dispositivo) -> None:
    for i, tipo in enumerate(SECUENCIA):
        momento = MEDIODIA + timedelta(minutes=10 * i)
        with _a_las(momento):
            assert servicios.identificar(dispositivo, NOMBRE).siguiente is tipo
            r = _checar(dispositivo, tipo)
        assert not r.repetida
        assert r.checada.registrada_en == momento
        assert r.hora_local.strftime("%H:%M") == f"12:{i}0"
    with _a_las(MEDIODIA + timedelta(hours=1)):
        assert servicios.identificar(dispositivo, NOMBRE).siguiente is None
        for tipo in SECUENCIA:
            with pytest.raises(servicios.PantallaDesactualizada):
                _checar(dispositivo, tipo)
    assert Checada.objects.count() == 4
    c = Checada.objects.first()
    assert c is not None
    assert (c.puesto, c.dispositivo, c.fecha_local) == (
        dispositivo.puesto,
        dispositivo,
        date(2026, 11, 30),
    )


@pytest.mark.parametrize("hechas", [0, 1, 2, 3])
def test_solo_se_acepta_la_que_toca(
    empleado: Empleado, dispositivo: Dispositivo, hechas: int, reloj: Reloj
) -> None:
    for tipo in SECUENCIA[:hechas]:
        _checar(dispositivo, tipo)
        reloj.avanzar()
    for tipo in SECUENCIA:
        if tipo is not SECUENCIA[hechas]:
            with pytest.raises(servicios.PantallaDesactualizada):
                _checar(dispositivo, tipo)
    assert Checada.objects.count() == hechas


def test_fecha_local_en_la_zona_del_celular(
    empleado: Empleado, dispositivo: Dispositivo, otro_celular: Dispositivo
) -> None:
    """A las 05:30 UTC del día 1 ya es día 1 en Cancún y todavía día 30 en Tijuana."""
    momento = datetime(2026, 12, 1, 5, 30, tzinfo=UTC)
    with _a_las(momento):
        assert _checar(dispositivo, E).checada.fecha_local == date(2026, 12, 1)
    with _a_las(momento + timedelta(minutes=5)):
        assert _checar(otro_celular, E).checada.fecha_local == date(2026, 11, 30)


def test_al_dia_siguiente_empieza_de_nuevo(empleado: Empleado, dispositivo: Dispositivo) -> None:
    with _a_las(datetime(2026, 12, 1, 4, 54, 59, tzinfo=UTC)):  # 23:54:59 del 30
        _checar(dispositivo, E)
    with _a_las(datetime(2026, 12, 1, 5, 0, tzinfo=UTC)):  # 00:00 del 1
        assert servicios.identificar(dispositivo, NOMBRE).siguiente is E


def test_fuera_de_puesto(
    empleado: Empleado,
    dispositivo: Dispositivo,
    otro_celular: Dispositivo,
    otro_puesto: Puesto,
    reloj: Reloj,
) -> None:
    dentro = _checar(dispositivo, E).checada
    reloj.avanzar()
    fuera = _checar(otro_celular, SC).checada
    assert (dentro.fuera_de_puesto, dentro.puesto) == (False, dispositivo.puesto)
    assert (fuera.fuera_de_puesto, fuera.puesto) == (True, otro_puesto)
    # Cambiar de puesto después no altera lo registrado.
    Empleado.objects.update(puesto=otro_puesto)
    assert Checada.objects.get(pk=dentro.pk).fuera_de_puesto is False


def test_idempotencia(empleado: Empleado, dispositivo: Dispositivo) -> None:
    ficha, solicitud = _ficha(dispositivo), uuid.uuid4()
    a = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    b = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    assert (a.repetida, b.repetida) == (False, True)
    assert (a.checada, a.hora_local) == (b.checada, b.hora_local)
    assert Checada.objects.count() == 1


def test_reintento_con_la_ficha_vencida_confirma_lo_registrado(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    ficha, solicitud = _ficha(dispositivo), uuid.uuid4()
    servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    with override_settings(CELULAR_FICHA_SEGUNDOS=-1):
        assert servicios.registrar_checada(dispositivo, ficha, E, solicitud).repetida
        with pytest.raises(servicios.FichaInvalida):
            servicios.registrar_checada(dispositivo, ficha, SC, uuid.uuid4())


def test_solicitud_ajena(
    empleado: Empleado, dispositivo: Dispositivo, otro_celular: Dispositivo
) -> None:
    solicitud = uuid.uuid4()
    servicios.registrar_checada(dispositivo, _ficha(dispositivo), E, solicitud)
    Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=empleado.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    casos = [
        (dispositivo, _ficha(dispositivo, "persona ficticia dos"), E),
        (otro_celular, _ficha(otro_celular), E),
        (dispositivo, _ficha(dispositivo), SC),
    ]
    for celular, ficha, tipo in casos:
        with pytest.raises(servicios.SolicitudInvalida):
            servicios.registrar_checada(celular, ficha, tipo, solicitud)
    assert Checada.objects.count() == 1


def test_ficha_de_otro_celular(
    empleado: Empleado, dispositivo: Dispositivo, otro_celular: Dispositivo
) -> None:
    with pytest.raises(servicios.FichaInvalida):
        servicios.registrar_checada(otro_celular, _ficha(dispositivo), E, uuid.uuid4())


def test_ficha_alterada_o_de_otro_uso(empleado: Empleado, dispositivo: Dispositivo) -> None:
    buena = _ficha(dispositivo)
    ajena = signing.dumps({"c": str(dispositivo.pk), "e": empleado.pk}, salt="otra")
    for ficha in (
        "",
        "x",
        buena[:-1],
        "A" + buena,
        ajena,
        "\x00",
        "ñ:ñ:ñ",
        "\ud800:a:b",
        "a" * 10_000,
        None,
        5,
    ):
        with pytest.raises(servicios.FichaInvalida):
            servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())  # type: ignore[arg-type]
    assert not Checada.objects.exists()


def test_ficha_vence_a_los_dos_minutos(empleado: Empleado, dispositivo: Dispositivo) -> None:
    ficha = _ficha(dispositivo)
    ahora = time.time()
    with (
        patch("django.core.signing.time.time", return_value=ahora + 123),
        pytest.raises(servicios.FichaInvalida),
    ):
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())
    with patch("django.core.signing.time.time", return_value=ahora + 118):
        assert servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())


def test_celular_revocado_durante_la_peticion(
    empleado: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    ficha = _ficha(dispositivo)
    celulares.revocar(dispositivo.pk, "Celular perdido", admin)
    with pytest.raises(servicios.CelularNoValido):
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())


def test_celular_suspendido_durante_la_peticion(
    empleado: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    ficha = _ficha(dispositivo)
    celulares.suspender(dispositivo.pk, "Se queda en la oficina", admin)
    with pytest.raises(servicios.CelularSuspendido):
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())
    assert not Checada.objects.exists()
    celulares.reactivar(dispositivo.pk, "Ya regresó al puesto", admin)
    assert servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())


def test_reintento_tras_suspender_confirma_lo_ya_registrado(
    empleado: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    """Se registró pero la respuesta se perdió; mientras, lo suspendieron (D-128)."""
    ficha, solicitud = _ficha(dispositivo), uuid.uuid4()
    primera = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    celulares.suspender(dispositivo.pk, "Se queda en la oficina", admin)
    otra = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    assert otra.repetida and otra.checada == primera.checada
    with pytest.raises(servicios.CelularSuspendido):  # algo nuevo sí se rechaza
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())
    assert Checada.objects.count() == 1


def test_puesto_desactivado_durante_la_peticion(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    ficha = _ficha(dispositivo)
    Puesto.objects.update(activo=False)
    with pytest.raises(servicios.CelularNoValido):
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())


def test_empleado_dado_de_baja_entre_pantallas(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    ficha = _ficha(dispositivo)
    Empleado.objects.update(fecha_baja=date(2026, 1, 2))
    with pytest.raises(servicios.EmpleadoNoActivo):
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4())


def test_jornada_inconsistente(empleado: Empleado, dispositivo: Dispositivo) -> None:
    with _a_las(MEDIODIA):
        Checada.objects.create(
            empleado=empleado,
            dispositivo=dispositivo,
            puesto=dispositivo.puesto,
            fuera_de_puesto=False,
            zona_horaria="America/Cancun",
            tipo=S,
            registrada_en=MEDIODIA,
            fecha_local=date(2026, 11, 30),
            id_solicitud=uuid.uuid4(),
        )
        with pytest.raises(servicios.JornadaInconsistente):
            servicios.identificar(dispositivo, NOMBRE)


# --- Ubicación --------------------------------------------------------------------


def test_se_guarda_la_ubicacion(
    empleado: Empleado, dispositivo: Dispositivo, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="asistencia")
    lugar = servicios.leer_ubicacion(21.161908123, -86.851528, 12.6)
    servicios.registrar_checada(dispositivo, _ficha(dispositivo), E, uuid.uuid4(), lugar)
    c = Checada.objects.get()
    assert (c.latitud, c.longitud, c.precision_m) == (
        Decimal("21.161908"),
        Decimal("-86.851528"),
        13,
    )
    assert "21.16" not in caplog.text


@pytest.mark.parametrize(
    ("lat", "lon"),
    [
        (None, None),
        (21, None),
        ("x", 1),
        (float("nan"), 1),
        (1, float("inf")),
        (90.1, 0),
        (0, -180.1),
        ("1e999999", 0),
        ([], {}),
        ("1e1000000", 0),
        (0, "-1e1000000"),
        ("1" * 41, 0),
        (b"1", 0),
        (True, 0),
    ],
)
def test_ubicacion_no_valida_se_ignora(lat: object, lon: object) -> None:
    assert servicios.leer_ubicacion(lat, lon, 5) is None


@pytest.mark.parametrize(
    "precision", [None, "x", -1, float("nan"), 10**9, "1e999999", "1e1000000", []]
)
def test_precision_no_valida_no_descarta_la_ubicacion(precision: object) -> None:
    lugar = servicios.leer_ubicacion(90, -180, precision)
    assert lugar is not None and lugar.precision_m is None


def test_sin_ubicacion_se_registra_igual(empleado: Empleado, dispositivo: Dispositivo) -> None:
    c = _checar(dispositivo, E).checada
    assert (c.latitud, c.longitud, c.precision_m) == (None, None, None)


def test_nombre_vacio_no_gasta_el_limite(empleado: Empleado, dispositivo: Dispositivo) -> None:
    for _ in range(22):
        with pytest.raises(servicios.NombreNoEncontrado):
            servicios.identificar(dispositivo, " . ")
    assert servicios.identificar(dispositivo, NOMBRE)


def test_un_retroceso_largo_del_reloj_no_traba_al_empleado(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    _checar(dispositivo, E)
    with _a_las(MEDIODIA - timedelta(hours=2)):
        _checar(dispositivo, SC)
    with _a_las(MEDIODIA + timedelta(minutes=10)):
        assert servicios.identificar(dispositivo, NOMBRE).siguiente is RC


@pytest.mark.parametrize(("segundos", "pronto"), [(1, True), (300, True), (301, False)])
def test_un_retroceso_corto_no_anula_el_tiempo_minimo(
    empleado: Empleado, dispositivo: Dispositivo, segundos: int, pronto: bool
) -> None:
    _checar(dispositivo, E)
    with _a_las(MEDIODIA - timedelta(seconds=segundos)):
        assert (servicios.identificar(dispositivo, NOMBRE).reciente is not None) is pronto


def test_otro_error_de_la_base_no_se_disfraza_ni_filtra_la_ubicacion(
    empleado: Empleado, dispositivo: Dispositivo, caplog: pytest.LogCaptureFixture
) -> None:
    ficha = _ficha(dispositivo)
    malo = servicios.Ubicacion(Decimal("91.123456"), Decimal(0))
    with pytest.raises(servicios.FalloAlGuardar) as info:
        servicios.registrar_checada(dispositivo, ficha, E, uuid.uuid4(), malo)
    assert "checada_ubicacion_valida" in caplog.text
    volcado = caplog.text + "".join(traceback.format_exception(info.value))
    assert "91.123456" not in volcado


def test_nombre_y_ubicacion_no_salen_en_repr(empleado: Empleado, dispositivo: Dispositivo) -> None:
    r = servicios.identificar(dispositivo, NOMBRE)
    lugar = servicios.leer_ubicacion(21.161908, -86.851528, 5)
    assert r.nombre not in repr(r) and r.ficha not in repr(r)
    assert "21.16" not in repr(lugar) and "86.85" not in repr(lugar)


def test_entero_gigante_no_rompe_la_ubicacion() -> None:
    enorme = 10**5000
    assert servicios.leer_ubicacion(enorme, 0, 5) is None
    lugar = servicios.leer_ubicacion(1, 1, enorme)
    assert lugar is not None and lugar.precision_m is None


# --- Tiempo mínimo, homónimos y zona (D-044 a D-046) -------------------------------


@pytest.mark.parametrize(("segundos", "pronto"), [(0, True), (299, True), (300, False)])
def test_tiempo_minimo_en_el_borde(
    empleado: Empleado, dispositivo: Dispositivo, reloj: Reloj, segundos: int, pronto: bool
) -> None:
    _checar(dispositivo, E)
    reloj.avanzar(segundos / 60)
    r = servicios.identificar(dispositivo, NOMBRE)
    if pronto:
        assert r.siguiente is None
        assert r.reciente is not None
        assert (r.reciente.tipo, f"{r.reciente.hora_local:%H:%M}") == (E, "12:00")
        with pytest.raises(servicios.DemasiadoPronto):
            servicios.registrar_checada(dispositivo, r.ficha, SC, uuid.uuid4())
        assert Checada.objects.count() == 1
    else:
        assert (r.siguiente, r.reciente) == (SC, None)
        assert _checar(dispositivo, SC)


def test_tiempo_minimo_tambien_en_otro_celular_y_otra_fecha(
    empleado: Empleado, dispositivo: Dispositivo, otro_celular: Dispositivo, reloj: Reloj
) -> None:
    reloj.ahora = datetime(2026, 12, 1, 5, 30, tzinfo=UTC)  # en Tijuana todavía es día 30
    _checar(dispositivo, E)
    reloj.avanzar(1)
    with pytest.raises(servicios.DemasiadoPronto):
        _checar(otro_celular, E)


def test_tiempo_minimo_no_afecta_a_otros(empleado: Empleado, dispositivo: Dispositivo) -> None:
    Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=empleado.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    _checar(dispositivo, E)
    assert _checar(dispositivo, E, "persona ficticia dos")


def test_tiempo_minimo_configurable(
    empleado: Empleado, dispositivo: Dispositivo, reloj: Reloj
) -> None:
    ConfiguracionReglas.objects.create(
        vigente_desde=date(2026, 11, 1),
        tolerancia_entrada_min=15,
        dias_laborales=[0, 1, 2, 3, 4, 5],
        regla_comida="B",
        duracion_comida_min=60,
        tolerancia_comida_min=0,
        minutos_entre_checadas=2,
        dudas_por_dia=3,
        motivo="Prueba del tiempo mínimo",
    )
    _checar(dispositivo, E)
    reloj.avanzar(1.9)
    with pytest.raises(servicios.DemasiadoPronto):
        _checar(dispositivo, SC)
    reloj.avanzar(0.1)
    assert _checar(dispositivo, SC)


def test_el_puesto_solo_se_muestra_con_homonimos(
    empleado: Empleado, dispositivo: Dispositivo, otro_puesto: Puesto, otro_celular: Dispositivo
) -> None:
    assert servicios.identificar(dispositivo, NOMBRE).puesto is None
    _homonimo(otro_puesto)
    assert servicios.identificar(dispositivo, NOMBRE).puesto == f"Puesto 1 ({SERVICIO})"
    assert servicios.identificar(otro_celular, NOMBRE).puesto == f"Puesto 2 ({SERVICIO})"


def test_la_zona_queda_fija_en_la_checada(empleado: Empleado, dispositivo: Dispositivo) -> None:
    ficha, solicitud = _ficha(dispositivo), uuid.uuid4()
    a = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    Puesto.objects.update(zona_horaria="America/Tijuana")
    dispositivo.refresh_from_db()
    b = servicios.registrar_checada(dispositivo, ficha, E, solicitud)
    assert Checada.objects.get().zona_horaria == "America/Cancun"
    assert f"{a.hora_local:%H:%M}" == f"{b.hora_local:%H:%M}" == "12:00"


def test_puestos_con_el_mismo_nombre_se_distinguen(
    empleado: Empleado, dispositivo: Dispositivo, otro_puesto: Puesto, otro_celular: Dispositivo
) -> None:
    otro = Servicio.objects.create(ciudad=otro_puesto.servicio.ciudad, nombre="Otro servicio")
    Puesto.objects.filter(pk=otro_puesto.pk).update(nombre="Puesto 1", servicio=otro)
    _homonimo(otro_puesto)
    otro_celular.refresh_from_db()
    vistos = {servicios.identificar(c, NOMBRE).puesto for c in (dispositivo, otro_celular)}
    assert len(vistos) == 2


@pytest.mark.parametrize("error", [SinConfiguracion("x"), ReglasInvalidas("x")])
def test_sin_reglas_validas_se_puede_checar(
    empleado: Empleado,
    dispositivo: Dispositivo,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
) -> None:
    with patch("asistencia.registros.servicios.reglas_vigentes", side_effect=error):
        assert _checar(dispositivo, E)
    assert "Sin reglas válidas" in caplog.text


def test_la_migracion_no_inventa_datos_en_checadas_previas(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    migracion = import_module("asistencia.registros.migrations.0003_checada_fuera_de_puesto_y_zona")
    migracion.exigir_tabla_vacia(apps, None)
    _checar(dispositivo, E)
    with pytest.raises(RuntimeError, match="checadas previas"):
        migracion.exigir_tabla_vacia(apps, None)


def test_homonimos_no_multiplican_las_consultas(
    empleado: Empleado,
    dispositivo: Dispositivo,
    otro_puesto: Puesto,
    django_assert_max_num_queries: Any,
) -> None:
    _homonimo(otro_puesto)
    with CaptureQueriesContext(connection) as dos:
        servicios.identificar(dispositivo, NOMBRE)
    for _ in range(3):
        _homonimo(otro_puesto)
    with django_assert_max_num_queries(len(dos.captured_queries)):
        assert servicios.identificar(dispositivo, NOMBRE).puesto
