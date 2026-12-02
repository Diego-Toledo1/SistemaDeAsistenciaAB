"""Vacaciones: registrar, cancelar y consultar las vigentes (D-072)."""

from __future__ import annotations

import uuid
from datetime import date

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import QuerySet

from asistencia.auditoria.models import Bitacora
from asistencia.personal.models import CancelacionVacaciones, Empleado, Vacaciones


class VacacionesInvalidas(Exception):
    """No se registró nada; el mensaje se puede mostrar al administrador."""


class VacacionesYaCanceladas(Exception):
    """Otra petición las canceló antes."""


def vigentes() -> QuerySet[Vacaciones]:
    return Vacaciones.objects.filter(cancelacion__isnull=True)


def _anotar(accion: str, v: Vacaciones, autor: User, ip: str | None) -> None:
    Bitacora.objects.create(
        actor=autor,
        accion=accion,
        objeto_tipo="Vacaciones",
        objeto_id=str(v.pk),
        detalle={
            "empleado": v.empleado_id,
            "primer_dia": v.primer_dia.isoformat(),
            "ultimo_dia": v.ultimo_dia.isoformat(),
        },
        ip=ip,
    )


@transaction.atomic
def registrar_vacaciones(
    empleado_id: int, primer_dia: date, ultimo_dia: date, autor: User, ip: str | None = None
) -> Vacaciones:
    if ultimo_dia < primer_dia:
        raise VacacionesInvalidas("El último día debe ser igual o posterior al primero.")
    # El candado evita que dos administradores registren a la vez fechas cruzadas.
    empleado = Empleado.objects.select_for_update().get(pk=empleado_id)
    if primer_dia < empleado.fecha_alta:
        raise VacacionesInvalidas("El primer día es anterior a la fecha de ingreso.")
    if empleado.fecha_baja is not None and ultimo_dia > empleado.fecha_baja:
        raise VacacionesInvalidas("El último día es posterior a la fecha de baja.")
    cruzadas = vigentes().filter(
        empleado=empleado, primer_dia__lte=ultimo_dia, ultimo_dia__gte=primer_dia
    )
    if cruzadas.exists():
        raise VacacionesInvalidas("Se cruzan con otras vacaciones ya registradas.")
    # Puede haber checadas en esos días: checar en vacaciones se permite y es
    # incidencia (D-081).
    v = Vacaciones.objects.create(
        empleado=empleado, primer_dia=primer_dia, ultimo_dia=ultimo_dia, autor=autor
    )
    _anotar("VACACIONES_REGISTRADAS", v, autor, ip)
    return v


@transaction.atomic
def cancelar_vacaciones(
    vacaciones_id: uuid.UUID, autor: User, ip: str | None = None
) -> CancelacionVacaciones:
    v = Vacaciones.objects.get(pk=vacaciones_id)
    # Mismo candado que al registrar: las dos operaciones van en fila.
    Empleado.objects.select_for_update().get(pk=v.empleado_id)
    if CancelacionVacaciones.objects.filter(vacaciones=v).exists():
        raise VacacionesYaCanceladas
    cancelacion = CancelacionVacaciones.objects.create(vacaciones=v, autor=autor)
    _anotar("VACACIONES_CANCELADAS", v, autor, ip)
    return cancelacion
