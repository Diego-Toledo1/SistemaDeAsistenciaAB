"""Incidencias de un periodo con su revisión (parte 5c).

Lo usan la lista de Incidencias y el Inicio ("Incidencias por revisar"), para
que los dos cuenten exactamente lo mismo.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.db.models import Q, QuerySet

from asistencia.dominio.evaluacion import Incidencia
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.personal.models import Empleado
from asistencia.registros.incidencias import revisiones
from asistencia.registros.models import Checada, RevisionIncidencia

# Días por omisión (una semana hasta hoy) y tope de la consulta (un mes).
DIAS_POR_OMISION = 7
DIAS_MAXIMO = 31


@dataclass(frozen=True, slots=True)
class Renglon:
    empleado: Empleado
    fecha: date
    incidencia: str
    incidencia_texto: str
    revision: RevisionIncidencia | None


def periodo_por_omision(hoy: date) -> tuple[date, date]:
    return hoy - timedelta(days=DIAS_POR_OMISION - 1), hoy


def empleados_del_periodo(qs: QuerySet[Empleado], desde: date, hasta: date) -> list[Empleado]:
    """Quienes trabajaban en el periodo y, además, quienes checaron en él fuera de
    su periodo laboral (su anomalía también se revisa)."""
    con_checadas = Checada.objects.filter(fecha_local__range=(desde, hasta)).values("empleado_id")
    activos = q.activos_entre(qs, desde, hasta).values("pk")
    return list(qs.filter(Q(pk__in=activos) | Q(pk__in=con_checadas)))


def renglones(
    empleados: Iterable[Empleado], desde: date, hasta: date, ahora: datetime
) -> list[Renglon]:
    """Cada incidencia de cada persona y día, en el orden de la lista."""
    lista = list(empleados)
    por_id = {e.pk: e for e in lista}
    hechas = revisiones(por_id, desde, hasta)
    salida = []
    for d in q.evaluar_periodo_lista(lista, desde, hasta, ahora):
        if d.resultado is None:
            continue
        for i in p.INCIDENCIAS:  # en el orden de la lista, no al azar
            if Incidencia(i) in d.resultado.incidencias:
                r = hechas.get((d.empleado_id, d.fecha, str(i)))
                salida.append(Renglon(por_id[d.empleado_id], d.fecha, str(i), p.INCIDENCIAS[i], r))
    return salida
