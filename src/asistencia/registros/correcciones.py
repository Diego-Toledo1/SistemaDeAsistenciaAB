"""Corregir una checada desde el panel: ajustar su hora o anularla (parte 5a, D-088).

La checada original nunca cambia: cada corrección se guarda aparte, con su
autor, su motivo y la fecha, y queda en la bitácora (D-058). El cálculo aplica
las correcciones al leer (``dominio.correcciones``).
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db import transaction

from asistencia.auditoria.models import Bitacora
from asistencia.dominio.correcciones import validar_ajuste, validar_anulacion
from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.personal.models import Empleado
from asistencia.registros.calculo import checadas_vigentes
from asistencia.registros.models import AccionCorreccion, Checada, Correccion

MOTIVO_MAXIMO = 300


class CorreccionInvalida(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""


@dataclass(frozen=True, slots=True)
class ChecadaDelDia:
    """Una checada original del día y lo que vale hoy."""

    id: uuid.UUID
    tipo: TipoChecada
    zona: ZoneInfo
    original: datetime
    vigente: datetime | None  # ``None`` = anulada
    corregida: bool


def checadas_del_dia(empleado: Empleado, fecha: date) -> list[ChecadaDelDia]:
    """Checadas originales del día (por su fecha local), en el orden de la jornada."""
    salida = []
    originales = Checada.objects.filter(empleado=empleado, fecha_local=fecha)
    correcciones: dict[uuid.UUID, list[Correccion]] = {}
    for k in Correccion.objects.filter(checada__in=originales).order_by("creada_en"):
        if k.checada_id is not None:
            correcciones.setdefault(k.checada_id, []).append(k)
    for c in originales:
        vigente: datetime | None = c.registrada_en
        for k in correcciones.get(c.pk, []):
            if vigente is None:
                break
            if k.accion == AccionCorreccion.ANULAR:
                vigente = None
            elif k.accion == AccionCorreccion.AJUSTAR_HORA:
                vigente = k.instante_corregido
        salida.append(
            ChecadaDelDia(
                c.pk,
                TipoChecada(c.tipo),
                ZoneInfo(c.zona_horaria),
                c.registrada_en,
                vigente,
                bool(correcciones.get(c.pk)),
            )
        )
    return sorted(salida, key=lambda c: SECUENCIA.index(c.tipo))


def version_del_dia(del_dia: list[ChecadaDelDia]) -> str:
    """Huella de lo que vale en el día: cambia con cualquier corrección de sus checadas.

    La confirmación la lleva y se compara al guardar: así no se guarda algo
    distinto de lo que el administrador vio, ni dos veces la misma corrección.
    """
    texto = "|".join(
        f"{c.id}:{'anulada' if c.vigente is None else c.vigente.isoformat()}" for c in del_dia
    )
    return hashlib.sha256(texto.encode()).hexdigest()[:32]


def revisar_motivo(texto: str) -> str:
    motivo = " ".join(texto.split())
    # Al menos una palabra de 3 letras o números seguidos: cumple la restricción
    # de la base (``correccion_motivo_obligatorio``) y no admite caracteres invisibles.
    if not re.search(r"[^\W_]{3,}", motivo):
        raise CorreccionInvalida("Explica el motivo con al menos una palabra.")
    if len(motivo) > MOTIVO_MAXIMO:
        raise CorreccionInvalida(f"El motivo debe tener a lo más {MOTIVO_MAXIMO} caracteres.")
    return motivo


CAMBIO_EN_EL_DIA = (
    "Las checadas de este día cambiaron mientras revisabas (otra corrección o un doble"
    " envío). Revisa de nuevo antes de guardar."
)
HORA_INEXISTENTE = "Esa hora no existe ese día por el cambio de horario."
HORA_REPETIDA = "Esa hora se repite ese día por el cambio de horario y no se puede saber cuál es."
SIN_CAMBIO = "Esa ya es la hora que vale."


def _checada(
    empleado_id: int, checada_id: uuid.UUID, *, bloquear: bool, version: str | None = None
) -> tuple[Empleado, ChecadaDelDia, date]:
    empleados = Empleado.objects.select_related("puesto")
    if bloquear:
        # El candado pone en fila las correcciones del mismo empleado: dos
        # administradores no pueden validar a la vez contra el mismo estado.
        empleados = empleados.select_for_update(of=("self",))
    empleado = empleados.get(pk=empleado_id)
    try:
        original = Checada.objects.get(pk=checada_id, empleado=empleado)
    except Checada.DoesNotExist:
        raise CorreccionInvalida("Esa checada no es de este empleado.") from None
    fecha = original.fecha_local
    del_dia = checadas_del_dia(empleado, fecha)
    if version is not None and version != version_del_dia(del_dia):
        raise CorreccionInvalida(CAMBIO_EN_EL_DIA)
    actual = next(c for c in del_dia if c.id == original.pk)
    if actual.vigente is None:
        raise CorreccionInvalida("Esa checada ya está anulada.")
    return empleado, actual, fecha


def hora_local(fecha: date, hora: time, zona: ZoneInfo) -> datetime:
    """La hora de reloj ``hora`` del día ``fecha`` en ``zona``; rechaza las que el
    cambio de horario salta o repite (no se adivina cuál quiso decir)."""
    local = datetime.combine(fecha, hora.replace(second=0, microsecond=0), tzinfo=zona)
    ida_y_vuelta = local.astimezone(UTC).astimezone(zona)
    if ida_y_vuelta.replace(tzinfo=None) != local.replace(tzinfo=None):
        raise CorreccionInvalida(HORA_INEXISTENTE)
    if local.replace(fold=1).utcoffset() != local.utcoffset():
        raise CorreccionInvalida(HORA_REPETIDA)
    return local


def revisar_ajuste(
    empleado_id: int,
    checada_id: uuid.UUID,
    hora: time,
    ahora: datetime,
    *,
    bloquear: bool = False,
    version: str | None = None,
) -> tuple[ChecadaDelDia, datetime]:
    """Valida sin guardar. La hora nueva se lee en la zona y el día de la checada (D-046)."""
    empleado, actual, fecha = _checada(empleado_id, checada_id, bloquear=bloquear, version=version)
    nueva = hora_local(fecha, hora, actual.zona)
    if nueva == actual.vigente:
        raise CorreccionInvalida(SIN_CAMBIO)
    error = validar_ajuste(checadas_vigentes(empleado, fecha), actual.tipo, nueva, ahora)
    if error:
        raise CorreccionInvalida(error)
    return actual, nueva


def revisar_anulacion(
    empleado_id: int, checada_id: uuid.UUID, *, bloquear: bool = False, version: str | None = None
) -> ChecadaDelDia:
    """Valida sin guardar."""
    empleado, actual, fecha = _checada(empleado_id, checada_id, bloquear=bloquear, version=version)
    error = validar_anulacion(checadas_vigentes(empleado, fecha), actual.tipo)
    if error:
        raise CorreccionInvalida(error)
    return actual


def _anotar(accion: str, k: Correccion, autor: User, ip: str | None) -> None:
    # Sin el motivo: puede llevar datos personales y ya queda en la corrección.
    Bitacora.objects.create(
        actor=autor,
        accion=accion,
        objeto_tipo="Correccion",
        objeto_id=str(k.pk),
        detalle={"empleado": k.empleado_id, "checada": str(k.checada_id)},
        ip=ip,
    )


@transaction.atomic
def ajustar_hora(
    empleado_id: int,
    checada_id: uuid.UUID,
    hora: time,
    motivo: str,
    autor: User,
    ahora: datetime,
    ip: str | None = None,
    version: str | None = None,
) -> Correccion:
    """``version``: la de ``version_del_dia`` que vio el administrador al confirmar."""
    texto = revisar_motivo(motivo)
    _, nueva = revisar_ajuste(empleado_id, checada_id, hora, ahora, bloquear=True, version=version)
    k = Correccion.objects.create(
        accion=AccionCorreccion.AJUSTAR_HORA,
        empleado_id=empleado_id,
        checada_id=checada_id,
        instante_corregido=nueva,
        motivo=texto,
        autor=autor,
    )
    _anotar("CHECADA_AJUSTADA", k, autor, ip)
    return k


@transaction.atomic
def anular(
    empleado_id: int,
    checada_id: uuid.UUID,
    motivo: str,
    autor: User,
    ip: str | None = None,
    version: str | None = None,
) -> Correccion:
    texto = revisar_motivo(motivo)
    revisar_anulacion(empleado_id, checada_id, bloquear=True, version=version)
    k = Correccion.objects.create(
        accion=AccionCorreccion.ANULAR,
        empleado_id=empleado_id,
        checada_id=checada_id,
        motivo=texto,
        autor=autor,
    )
    _anotar("CHECADA_ANULADA", k, autor, ip)
    return k
