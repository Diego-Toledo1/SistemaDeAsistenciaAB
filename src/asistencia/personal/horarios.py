"""Horarios desde el panel (D-124): catálogo y horario de cada persona con fecha "desde".

- Un horario se crea, se renombra y se desactiva; nunca se borra. Sus horas solo
  se cambian si nunca se asignó: cambiarían días pasados de quien lo tiene. Para
  otras horas se crea otro horario y se cambia a las personas.
- El horario de una persona es un historial de solo inserción: desde la fecha
  elegida (pasada para corregir, o hasta 60 días adelante) sus días se calculan
  con el horario nuevo; los anteriores no cambian.

Todo va a la bitácora; el motivo del cambio de horario va solo al historial de
la persona (puede traer datos personales).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import Any

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.comun.texto import limpiar
from asistencia.dominio.evaluacion import Horario as HorarioDominio
from asistencia.dominio.evaluacion import HorarioInvalido
from asistencia.personal.empleados import (
    DIAS_ADELANTE_ALTA,
    DatosInvalidos,
    YaGuardado,
    _con_candado,
    _reciente,
    revisar_motivo,
)
from asistencia.personal.models import (
    ORDEN_HORARIO,
    AsignacionHorario,
    Empleado,
    Horario,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.registros.calculo import hoy_en

# Candado de transacción para el catálogo de horarios (nombres sin repetir).
_CANDADO = 7_100_003
_VENTANA_DOBLE_ENVIO = timedelta(minutes=2)
NOMBRE_MAXIMO = 100
# Una jornada de menos de una hora es casi siempre un error al escribir la salida.
DURACION_MINIMA = 60
DIAS_ADELANTE_HORARIO = DIAS_ADELANTE_ALTA


class HorarioYaGuardado(Exception):
    """Doble envío: el mismo horario ya se había creado (``horario``)."""

    def __init__(self, horario: Horario) -> None:
        super().__init__()
        self.horario = horario


@dataclass(frozen=True, slots=True)
class DatosHorario:
    nombre: str
    entrada: time
    salida: time


def _candado() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_CANDADO])


def clave_nombre(nombre: str) -> str:
    """Para comparar: sin mayúsculas, acentos ni espacios de más."""
    sin_acentos = unicodedata.normalize("NFKD", " ".join(nombre.casefold().split()))
    return "".join(c for c in sin_acentos if not unicodedata.combining(c))


def _minutos(t: time) -> int:
    return t.hour * 60 + t.minute


def _revisar_nombre(texto: str, errores: dict[str, str]) -> str:
    nombre = limpiar(texto)
    if not nombre:
        errores["nombre"] = "Escribe el nombre."
    elif not any(unicodedata.category(c).startswith("L") for c in nombre):
        errores["nombre"] = "El nombre necesita al menos una letra."
    elif len(nombre) > NOMBRE_MAXIMO:
        errores["nombre"] = f"El nombre debe tener a lo más {NOMBRE_MAXIMO} caracteres."
    return nombre


def _lanzar(errores: dict[str, str]) -> None:
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)


def revisar(d: DatosHorario) -> tuple[str, time, int]:
    """Nombre limpio, hora de entrada (sin segundos) y duración en minutos.

    Todos los errores a la vez, cada uno con su campo.
    """
    errores: dict[str, str] = {}
    nombre = _revisar_nombre(d.nombre, errores)
    entrada = d.entrada.replace(second=0, microsecond=0)
    salida = d.salida.replace(second=0, microsecond=0)
    duracion = _minutos(salida) - _minutos(entrada)
    if duracion <= 0:
        errores["salida"] = (
            "La salida debe ser después de la entrada, el mismo día: solo hay turnos de día."
        )
    elif duracion < DURACION_MINIMA:
        errores["salida"] = "La jornada debe durar al menos una hora."
    else:
        try:
            HorarioDominio(entrada, duracion)
        except HorarioInvalido as ex:  # no debería pasar: ya se revisó arriba
            errores["salida"] = str(ex)
    _lanzar(errores)
    return nombre, entrada, duracion


def _repetido(nombre: str, excepto: int | None = None) -> Horario | None:
    clave = clave_nombre(nombre)
    otros = Horario.objects.only("pk", "nombre", "activo")
    if excepto is not None:
        otros = otros.exclude(pk=excepto)
    for h in otros:
        if clave_nombre(h.nombre) == clave:
            return h
    return None


def _bitacora(
    accion: str, objeto: Any, detalle: dict[str, Any], actor: User, ip: str | None
) -> None:
    Bitacora.objects.create(
        actor=actor,
        accion=accion,
        objeto_tipo=type(objeto).__name__,
        objeto_id=str(objeto.pk),
        detalle=detalle,
        ip=ip,
    )


def _detalle(h: Horario) -> dict[str, Any]:
    return {
        "nombre": h.nombre,
        "entrada": h.hora_entrada.strftime("%H:%M"),
        "duracion_min": h.duracion_min,
    }


def usado(h: Horario) -> bool:
    """Ya se asignó alguna vez: sus horas ya cuentan en días de alguien."""
    return AsignacionHorario.objects.filter(horario=h).exists()


@transaction.atomic
def crear(d: DatosHorario, actor: User, ip: str | None = None) -> Horario:
    nombre, entrada, duracion = revisar(d)
    _candado()
    otro = _repetido(nombre)
    if otro is not None:
        reciente = Bitacora.objects.filter(
            accion="HORARIO_CREADO",
            objeto_tipo="Horario",
            objeto_id=str(otro.pk),
            actor=actor,
            creada_en__gte=timezone.now() - _VENTANA_DOBLE_ENVIO,
        ).exists()
        mismo = (otro.nombre, otro.hora_entrada, otro.duracion_min) == (nombre, entrada, duracion)
        if reciente and mismo:
            raise HorarioYaGuardado(otro)
        inactivo = "" if otro.activo else " (está inactivo; puedes reactivarlo)"
        raise DatosInvalidos(
            f"Ya hay un horario con ese nombre: {otro.nombre}{inactivo}.", "nombre"
        )
    try:
        with transaction.atomic():
            h = Horario.objects.create(nombre=nombre, hora_entrada=entrada, duracion_min=duracion)
    except IntegrityError:  # otra vía sin el candado; no debería pasar
        raise DatosInvalidos("Ya hay un horario con ese nombre.", "nombre") from None
    _bitacora("HORARIO_CREADO", h, _detalle(h), actor, ip)
    return h


@transaction.atomic
def cambiar(pk: int, d: DatosHorario, actor: User, ip: str | None = None) -> list[str]:
    """Cambia el nombre y, si nunca se asignó, las horas. Dice qué cambió."""
    nombre, entrada, duracion = revisar(d)
    _candado()
    h = Horario.objects.select_for_update().filter(pk=pk).first()
    if h is None:
        raise DatosInvalidos("Ese horario ya no existe.")
    campos = []
    if (entrada, duracion) != (h.hora_entrada, h.duracion_min):
        if usado(h):
            raise DatosInvalidos(
                "Este horario ya se asignó: sus horas no se cambian, porque cambiarían los"
                " días pasados de quien lo tiene. Crea un horario nuevo y cambia a las"
                " personas con fecha desde.",
                "entrada",
            )
        campos += ["hora_entrada", "duracion_min"]
    return _guardar(h, nombre, entrada, duracion, campos, actor, ip)


@transaction.atomic
def renombrar(pk: int, texto: str, actor: User, ip: str | None = None) -> list[str]:
    """Solo el nombre: para un horario ya asignado (sus horas quedan como están)."""
    errores: dict[str, str] = {}
    nombre = _revisar_nombre(texto, errores)
    _lanzar(errores)
    _candado()
    h = Horario.objects.select_for_update().filter(pk=pk).first()
    if h is None:
        raise DatosInvalidos("Ese horario ya no existe.")
    return _guardar(h, nombre, h.hora_entrada, h.duracion_min, [], actor, ip)


def _guardar(
    h: Horario,
    nombre: str,
    entrada: time,
    duracion: int,
    campos: list[str],
    actor: User,
    ip: str | None,
) -> list[str]:
    antes = _detalle(h)
    h.hora_entrada, h.duracion_min = entrada, duracion
    if nombre != h.nombre:
        otro = _repetido(nombre, excepto=h.pk)
        if otro is not None:
            raise DatosInvalidos(f"Ya hay un horario con ese nombre: {otro.nombre}.", "nombre")
        h.nombre = nombre
        campos.append("nombre")
    if not campos:
        return []
    try:
        with transaction.atomic():
            h.save(update_fields=campos)
    except IntegrityError:
        raise DatosInvalidos("Ya hay un horario con ese nombre.", "nombre") from None
    _bitacora("HORARIO_CAMBIADO", h, {"antes": antes, "despues": _detalle(h)}, actor, ip)
    return campos


@transaction.atomic
def cambiar_estado(pk: int, activo: bool, actor: User, ip: str | None = None) -> bool:
    """Activa o desactiva. ``False`` si ya estaba así (doble envío)."""
    _candado()
    h = Horario.objects.select_for_update().filter(pk=pk).first()
    if h is None:
        raise DatosInvalidos("Ese horario ya no existe.")
    if h.activo == activo:
        return False
    h.activo = activo
    h.save(update_fields=["activo"])
    _bitacora("HORARIO_ACTIVADO" if activo else "HORARIO_DESACTIVADO", h, _detalle(h), actor, ip)
    return True


def personas_por_horario(dia: date) -> dict[int, int]:
    """Cuántas personas activas en ``dia`` tienen cada horario ese día."""
    activos = Empleado.objects.filter(fecha_alta__lte=dia).exclude(fecha_baja__lt=dia)
    vigente: dict[int, int] = {}
    for empleado_id, horario_id in (
        AsignacionHorario.objects.filter(empleado__in=activos, vigente_desde__lte=dia)
        .order_by("empleado_id", *ORDEN_HORARIO)
        .values_list("empleado_id", "horario_id")
    ):
        vigente[empleado_id] = horario_id  # el último de cada persona
    cuenta: dict[int, int] = {}
    for horario_id in vigente.values():
        cuenta[horario_id] = cuenta.get(horario_id, 0) + 1
    return cuenta


# --- Horario de una persona ---------------------------------------------------------


def horario_en(e: Empleado, dia: date) -> AsignacionHorario | None:
    """La asignación que vale ese día (la última de la fecha más reciente)."""
    asignacion: AsignacionHorario | None = (
        AsignacionHorario.objects.filter(empleado=e, vigente_desde__lte=dia)
        .select_related("horario")
        .order_by(*(f"-{c}" for c in ORDEN_HORARIO))
        .first()
    )
    return asignacion


def cambio_siguiente(e: Empleado, desde: date) -> AsignacionHorario | None:
    """El cambio de horario que sigue a ``desde``: hasta ahí vale uno con fecha anterior."""
    fecha = (
        AsignacionHorario.objects.filter(empleado=e, vigente_desde__gt=desde)
        .order_by("vigente_desde")
        .values_list("vigente_desde", flat=True)
        .first()
    )
    # En esa fecha puede haber correcciones: vale la última.
    return None if fecha is None else horario_en(e, fecha)


def historial(e: Empleado) -> list[AsignacionHorario]:
    """Del más reciente al más antiguo; en la misma fecha, primero la que vale."""
    return list(
        AsignacionHorario.objects.filter(empleado=e)
        .select_related("horario", "autor")
        .order_by(*(f"-{c}" for c in ORDEN_HORARIO))
    )


@sensitive_variables()
@transaction.atomic
def asignar(
    pk: int,
    horario_id: int,
    desde: date,
    texto_motivo: str,
    actor: User,
    ip: str | None = None,
) -> AsignacionHorario:
    """Desde ``desde`` (desde su ingreso y hasta 60 días adelante, sin pasar de su
    baja) sus días se calculan con ``horario_id``; los anteriores no cambian."""
    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    # El mismo candado que la baja y el cambio de puesto: la baja revisa la fecha.
    e = _con_candado(pk)
    # Bloqueado: si otro administrador lo desactiva en este momento, se espera y se
    # vuelve a revisar que siga activo.
    nuevo = Horario.objects.select_for_update().filter(pk=horario_id, activo=True).first()
    if nuevo is None:
        errores["horario"] = "Elige un horario activo."
    # El "hoy" del puesto, el mismo que muestra la pantalla.
    maximo = hoy_en(e.puesto.zona_horaria) + timedelta(days=DIAS_ADELANTE_HORARIO)
    if not (e.fecha_alta <= desde <= maximo):
        errores["desde"] = (
            f"Debe ser desde su ingreso ({e.fecha_alta:%d/%m/%Y}) y a lo más"
            f" {DIAS_ADELANTE_HORARIO} días adelante."
        )
    elif e.fecha_baja is not None and desde > e.fecha_baja:
        errores["desde"] = f"Tiene baja desde el {e.fecha_baja:%d/%m/%Y}."
    if not errores and nuevo is not None:
        actual = horario_en(e, desde)
        if actual is not None and actual.horario_id == nuevo.pk:
            if _reciente(e, TipoMovimiento.CAMBIO_HORARIO, actor, desde):
                raise YaGuardado(e)
            errores["horario"] = (
                f"Ese día ya tenía ese horario (desde el {actual.vigente_desde:%d/%m/%Y})."
            )
    if errores or nuevo is None:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    anterior = horario_en(e, desde)
    a = AsignacionHorario.objects.create(
        empleado=e, horario=nuevo, vigente_desde=desde, autor=actor
    )
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.CAMBIO_HORARIO, fecha=desde, motivo=motivo, autor=actor
    )
    _bitacora(
        "EMPLEADO_HORARIO",
        e,
        {
            "antes": anterior.horario_id if anterior else None,
            "despues": nuevo.pk,
            "desde": desde.isoformat(),
        },
        actor,
        ip,
    )
    return a
