"""Corregir una checada desde el panel: ajustar su hora o anularla (partes 5a y 5b, D-088).

Se corrigen las checadas del celular y los registros manuales. La checada original
(o el registro manual) nunca cambia: cada corrección se guarda aparte, con su
autor, su motivo y la fecha, y queda en la bitácora (D-058). El cálculo aplica
las correcciones al leer (``dominio.correcciones``).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q

from asistencia.auditoria.models import Bitacora
from asistencia.comun.texto import limpiar, tiene_palabra
from asistencia.dominio.correcciones import validar_ajuste, validar_anulacion
from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import Empleado
from asistencia.registros.calculo import checadas_vigentes
from asistencia.registros.models import AccionCorreccion, Checada, Correccion

MOTIVO_MAXIMO = 300


class CorreccionInvalida(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""


@dataclass(frozen=True, slots=True)
class ChecadaDelDia:
    """Una checada del día (del celular o registro manual) y lo que vale hoy."""

    id: uuid.UUID
    tipo: TipoChecada
    zona: ZoneInfo
    original: datetime
    vigente: datetime | None  # ``None`` = anulada
    corregida: bool
    manual: bool = False
    # Hay otra vigente del mismo tipo ese día: solo se puede anular una.
    repetida: bool = False


def _aplicar(inicio: datetime, correcciones: list[Correccion]) -> datetime | None:
    vigente: datetime | None = inicio
    for k in correcciones:
        if vigente is None:
            break
        if k.accion == AccionCorreccion.ANULAR:
            vigente = None
        elif k.accion == AccionCorreccion.AJUSTAR_HORA:
            vigente = k.instante_corregido
    return vigente


def _manuales_del_dia(empleado: Empleado, fecha: date) -> list[Correccion]:
    """Registros manuales cuyo día local (en su zona) es ``fecha``."""
    inicio = datetime.combine(fecha - timedelta(days=1), time.min, tzinfo=UTC)
    fin = datetime.combine(fecha + timedelta(days=2), time.min, tzinfo=UTC)
    return [
        m
        for m in Correccion.objects.filter(
            empleado=empleado,
            accion=AccionCorreccion.AGREGAR,
            instante_corregido__range=(inicio, fin),
        )
        if m.instante_corregido is not None
        and m.zona_horaria is not None
        and fecha_local(m.instante_corregido, ZoneInfo(m.zona_horaria)) == fecha
    ]


def checadas_del_dia(empleado: Empleado, fecha: date) -> list[ChecadaDelDia]:
    """Checadas del celular (por su fecha local) y registros manuales del día,
    en el orden de la jornada, con lo que vale de cada una."""
    originales = list(Checada.objects.filter(empleado=empleado, fecha_local=fecha))
    manuales = _manuales_del_dia(empleado, fecha)
    correcciones: dict[uuid.UUID, list[Correccion]] = {}
    for k in Correccion.objects.filter(
        Q(checada__in=[c.pk for c in originales])
        | Q(correccion_corregida__in=[m.pk for m in manuales])
    ).order_by("creada_en"):
        objetivo = k.checada_id or k.correccion_corregida_id
        if objetivo is not None:
            correcciones.setdefault(objetivo, []).append(k)
    salida = [
        ChecadaDelDia(
            c.pk,
            TipoChecada(c.tipo),
            ZoneInfo(c.zona_horaria),
            c.registrada_en,
            _aplicar(c.registrada_en, correcciones.get(c.pk, [])),
            bool(correcciones.get(c.pk)),
        )
        for c in originales
    ]
    for m in manuales:
        if m.instante_corregido is None or m.tipo is None:
            continue  # no ocurre: lo exige la restricción de la base
        salida.append(
            ChecadaDelDia(
                m.pk,
                TipoChecada(m.tipo),
                ZoneInfo(str(m.zona_horaria)),
                m.instante_corregido,
                _aplicar(m.instante_corregido, correcciones.get(m.pk, [])),
                bool(correcciones.get(m.pk)),
                manual=True,
            )
        )
    tipos = [c.tipo for c in salida if c.vigente is not None]
    salida = [
        c if c.vigente is None or tipos.count(c.tipo) == 1 else replace(c, repetida=True)
        for c in salida
    ]
    return sorted(salida, key=lambda c: (SECUENCIA.index(c.tipo), c.manual))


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
    motivo = limpiar(texto)
    # Al menos una palabra de 3 letras seguidas (los números solos no explican nada):
    # cumple la restricción de la base (``correccion_motivo_obligatorio``) y no
    # admite caracteres invisibles.
    if not tiene_palabra(motivo):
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
REPETIDA = "Hay dos checadas de este tipo ese día: primero anula la que no vale."


def empleado_con_candado(empleado_id: int, *, bloquear: bool) -> Empleado:
    empleados = Empleado.objects.select_related("puesto")
    if bloquear:
        # El candado pone en fila los cambios a las checadas del mismo empleado:
        # dos administradores no pueden validar a la vez contra el mismo estado.
        empleados = empleados.select_for_update(of=("self",))
    return empleados.get(pk=empleado_id)


def _fecha_de(empleado: Empleado, objetivo_id: uuid.UUID) -> date:
    """Día local de una checada del celular o de un registro manual del empleado."""
    original = Checada.objects.filter(pk=objetivo_id, empleado=empleado).only("fecha_local").first()
    if original is not None:
        fecha: date = original.fecha_local
        return fecha
    m = Correccion.objects.filter(
        pk=objetivo_id, empleado=empleado, accion=AccionCorreccion.AGREGAR
    ).first()
    if m is None or m.instante_corregido is None or m.zona_horaria is None:
        raise CorreccionInvalida("Esa checada no es de este empleado.")
    return fecha_local(m.instante_corregido, ZoneInfo(m.zona_horaria))


def _checada(
    empleado_id: int, checada_id: uuid.UUID, *, bloquear: bool, version: str | None = None
) -> tuple[Empleado, ChecadaDelDia, date]:
    empleado = empleado_con_candado(empleado_id, bloquear=bloquear)
    fecha = _fecha_de(empleado, checada_id)
    del_dia = checadas_del_dia(empleado, fecha)
    if version is not None and version != version_del_dia(del_dia):
        raise CorreccionInvalida(CAMBIO_EN_EL_DIA)
    actual = next(c for c in del_dia if c.id == checada_id)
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
    if actual.repetida:
        raise CorreccionInvalida(REPETIDA)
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
    # Si hay otra del mismo tipo, anular una no deja hueco: es como se arregla.
    error = (
        None
        if actual.repetida
        else validar_anulacion(checadas_vigentes(empleado, fecha), actual.tipo)
    )
    if error:
        raise CorreccionInvalida(error)
    return actual


def _apunta_a(c: ChecadaDelDia) -> dict[str, uuid.UUID]:
    return {"correccion_corregida_id": c.id} if c.manual else {"checada_id": c.id}


def anotar(accion: str, k: Correccion, autor: User, ip: str | None) -> None:
    # Sin el motivo ni la ubicación: pueden llevar datos personales y ya quedan
    # en la corrección.
    detalle: dict[str, object] = {"empleado": k.empleado_id}
    if k.checada_id:
        detalle["checada"] = str(k.checada_id)
    if k.correccion_corregida_id:
        detalle["registro_manual"] = str(k.correccion_corregida_id)
    Bitacora.objects.create(
        actor=autor,
        accion=accion,
        objeto_tipo="Correccion",
        objeto_id=str(k.pk),
        detalle=detalle,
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
    actual, nueva = revisar_ajuste(
        empleado_id, checada_id, hora, ahora, bloquear=True, version=version
    )
    k = Correccion.objects.create(
        accion=AccionCorreccion.AJUSTAR_HORA,
        empleado_id=empleado_id,
        **_apunta_a(actual),
        instante_corregido=nueva,
        motivo=texto,
        autor=autor,
    )
    anotar("CHECADA_AJUSTADA", k, autor, ip)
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
    actual = revisar_anulacion(empleado_id, checada_id, bloquear=True, version=version)
    k = Correccion.objects.create(
        accion=AccionCorreccion.ANULAR,
        empleado_id=empleado_id,
        **_apunta_a(actual),
        motivo=texto,
        autor=autor,
    )
    anotar("CHECADA_ANULADA", k, autor, ip)
    return k
