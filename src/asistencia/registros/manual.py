"""Registro manual desde el panel (parte 5b, D-051, D-067, P-017).

El administrador registra una hora que no se checó desde el celular. Se guarda
como una corrección AGREGAR, aparte de las checadas, con su autor, su motivo, el
puesto, la zona horaria del puesto, si fue fuera del puesto del empleado y la
ubicación en texto, y queda en la bitácora. Nunca cambia una checada existente.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db import transaction

from asistencia.catalogos.models import Puesto
from asistencia.comun.texto import limpiar, tiene_palabra
from asistencia.dominio.correcciones import validar_agregado
from asistencia.dominio.jornada import TipoChecada
from asistencia.personal.empleados import puesto_en
from asistencia.personal.models import Empleado
from asistencia.personal.servicios import vigentes as vacaciones_vigentes
from asistencia.registros.calculo import checadas_vigentes
from asistencia.registros.correcciones import (
    CAMBIO_EN_EL_DIA,
    CorreccionInvalida,
    anotar,
    checadas_del_dia,
    empleado_con_candado,
    hora_local,
    revisar_motivo,
    version_del_dia,
)
from asistencia.registros.models import AccionCorreccion, Correccion

UBICACION_MAXIMA = 300
FUERA_DEL_PERIODO = (
    "Esa fecha está fuera de su periodo laboral (antes del ingreso o después de la baja)."
)
PUESTO_INACTIVO = "Ese puesto no está activo."


@dataclass(frozen=True, slots=True)
class PreviaManual:
    """Lo que se va a guardar, ya validado, para mostrarlo antes de confirmar."""

    empleado: Empleado
    puesto: Puesto
    tipo: TipoChecada
    instante: datetime
    zona: ZoneInfo
    fuera_de_puesto: bool
    ubicacion: str
    en_vacaciones: bool
    version: str


def revisar_ubicacion(texto: str) -> str:
    ubicacion = limpiar(texto)
    if not tiene_palabra(ubicacion):
        raise CorreccionInvalida("Escribe la ubicación con al menos una palabra.")
    if len(ubicacion) > UBICACION_MAXIMA:
        raise CorreccionInvalida(f"La ubicación debe tener a lo más {UBICACION_MAXIMA} caracteres.")
    return ubicacion


def revisar_registro(
    empleado_id: int,
    puesto_id: int,
    fecha: date,
    tipo: TipoChecada,
    hora: time,
    ubicacion: str,
    ahora: datetime,
    *,
    bloquear: bool = False,
    version: str | None = None,
) -> PreviaManual:
    """Valida sin guardar. ``version``: la del día que se confirmó (ver ``version_del_dia``)."""
    texto_ubicacion = revisar_ubicacion(ubicacion)
    empleado = empleado_con_candado(empleado_id, bloquear=bloquear)
    if fecha < empleado.fecha_alta or (empleado.fecha_baja and fecha > empleado.fecha_baja):
        raise CorreccionInvalida(FUERA_DEL_PERIODO)
    puesto = Puesto.objects.filter(pk=puesto_id).first()
    if puesto is None or not puesto.activo:
        raise CorreccionInvalida(PUESTO_INACTIVO)
    zona = ZoneInfo(puesto.zona_horaria)
    del_dia = checadas_del_dia(empleado, fecha)
    actual = version_del_dia(del_dia)
    if version is not None and version != actual:
        raise CorreccionInvalida(CAMBIO_EN_EL_DIA)
    instante = hora_local(fecha, hora, zona)
    error = validar_agregado(checadas_vigentes(empleado, fecha), tipo, instante, ahora)
    if error:
        raise CorreccionInvalida(error)
    return PreviaManual(
        empleado=empleado,
        puesto=puesto,
        tipo=tipo,
        instante=instante,
        zona=zona,
        # Contra el puesto que tenía ese día, no el actual (D-120).
        fuera_de_puesto=puesto.pk != puesto_en(empleado, fecha).pk,
        ubicacion=texto_ubicacion,
        en_vacaciones=vacaciones_vigentes()
        .filter(empleado=empleado, primer_dia__lte=fecha, ultimo_dia__gte=fecha)
        .exists(),
        version=actual,
    )


@transaction.atomic
def registrar_manual(
    empleado_id: int,
    puesto_id: int,
    fecha: date,
    tipo: TipoChecada,
    hora: time,
    ubicacion: str,
    motivo: str,
    autor: User,
    ahora: datetime,
    ip: str | None = None,
    version: str | None = None,
) -> Correccion:
    texto = revisar_motivo(motivo)
    previa = revisar_registro(
        empleado_id,
        puesto_id,
        fecha,
        tipo,
        hora,
        ubicacion,
        ahora,
        bloquear=True,
        version=version,
    )
    k = Correccion.objects.create(
        accion=AccionCorreccion.AGREGAR,
        empleado_id=empleado_id,
        tipo=tipo,
        instante_corregido=previa.instante,
        puesto=previa.puesto,
        zona_horaria=str(previa.zona),
        fuera_de_puesto=previa.fuera_de_puesto,
        ubicacion_texto=previa.ubicacion,
        motivo=texto,
        autor=autor,
    )
    anotar("REGISTRO_MANUAL", k, autor, ip)
    return k
