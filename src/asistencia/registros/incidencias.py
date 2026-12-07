"""Revisar una incidencia desde el panel (parte 5c, D-094).

El sistema calcula las incidencias; el administrador las revisa. La revisión se
guarda aparte, con autor, fecha y comentario, y queda en la bitácora (sin el
comentario). Revisar no cambia ninguna checada ni el cálculo.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction

from asistencia.auditoria.models import Bitacora
from asistencia.comun.texto import limpiar, tiene_palabra
from asistencia.dominio.evaluacion import Incidencia
from asistencia.registros.calculo import evaluar_periodo
from asistencia.registros.correcciones import empleado_con_candado
from asistencia.registros.models import (
    COMENTARIO_MAXIMO,
    INCIDENCIAS_REVISABLES,
    RevisionIncidencia,
)

YA_REVISADA = "Esa incidencia ya estaba revisada."
YA_NO_EXISTE = (
    "Esa incidencia ya no aparece en ese día (quizá se corrigió una checada). Revisa la lista."
)


class RevisionInvalida(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""


class IncidenciaYaRevisada(RevisionInvalida):
    pass


def revisar_comentario(texto: str) -> str:
    comentario = limpiar(texto)
    # Como el motivo de una corrección: al menos una palabra con letras.
    if not tiene_palabra(comentario):
        raise RevisionInvalida("Escribe un comentario con al menos una palabra.")
    if len(comentario) > COMENTARIO_MAXIMO:
        raise RevisionInvalida(f"El comentario debe tener a lo más {COMENTARIO_MAXIMO} caracteres.")
    return comentario


def incidencias_del_dia(empleado_id: int, fecha: date, ahora: datetime) -> frozenset[Incidencia]:
    """Lo que el cálculo marca hoy para ese día (vacío si no se pudo calcular)."""
    e = empleado_con_candado(empleado_id, bloquear=False)
    [dia] = evaluar_periodo([e], fecha, fecha, ahora)[e.pk]
    return frozenset() if dia.resultado is None else dia.resultado.incidencias


def revisiones(
    empleado_ids: Iterable[int], desde: date, hasta: date
) -> dict[tuple[int, date, str], RevisionIncidencia]:
    return {
        (r.empleado_id, r.fecha, r.incidencia): r
        for r in RevisionIncidencia.objects.filter(
            empleado_id__in=list(empleado_ids), fecha__range=(desde, hasta)
        ).select_related("autor")
    }


@transaction.atomic
def marcar_revisada(
    empleado_id: int,
    fecha: date,
    incidencia: str,
    comentario: str,
    autor: User,
    ahora: datetime,
    ip: str | None = None,
) -> RevisionIncidencia:
    if incidencia not in INCIDENCIAS_REVISABLES:
        raise RevisionInvalida("Esa incidencia no existe.")
    # Candado: dos administradores no revisan a la vez la misma persona.
    e = empleado_con_candado(empleado_id, bloquear=True)
    # Primero si ya está revisada: así no se pide corregir un comentario de más.
    if RevisionIncidencia.objects.filter(empleado=e, fecha=fecha, incidencia=incidencia).exists():
        raise IncidenciaYaRevisada(YA_REVISADA)
    texto = revisar_comentario(comentario)
    [dia] = evaluar_periodo([e], fecha, fecha, ahora)[e.pk]
    if dia.resultado is None or Incidencia(incidencia) not in dia.resultado.incidencias:
        raise RevisionInvalida(YA_NO_EXISTE)
    try:
        with transaction.atomic():
            r = RevisionIncidencia.objects.create(
                empleado=e, fecha=fecha, incidencia=incidencia, comentario=texto, autor=autor
            )
    except IntegrityError:  # la restricción única, por si algo se coló
        raise IncidenciaYaRevisada(YA_REVISADA) from None
    Bitacora.objects.create(
        actor=autor,
        accion="INCIDENCIA_REVISADA",
        objeto_tipo="RevisionIncidencia",
        objeto_id=str(r.pk),
        detalle={"empleado": e.pk, "fecha": fecha.isoformat(), "incidencia": incidencia},
        ip=ip,
    )
    return r
