"""Evaluación de días para muchos empleados a la vez (parte 2 del panel).

Lee todo lo necesario con un número fijo de consultas, sin importar cuántos
empleados o días se pidan, y entrega a cada día su resultado y su estado.
Un dato incompleto (sin horario, sin reglas) no detiene a los demás: ese día
sale con ``error``.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from asistencia.configuracion.models import ORDEN_REGLAS, ConfiguracionReglas
from asistencia.dominio.correcciones import (
    AccionCorreccion,
    ChecadaOriginal,
    CorreccionDato,
    aplicar_correcciones,
)
from asistencia.dominio.evaluacion import (
    AjusteFalta,
    ChecadaRepetida,
    EstadoMomento,
    Horario,
    HorarioInvalido,
    ResultadoDia,
    aplicar_ajuste_falta,
    aplicar_asistencia_por_ingreso,
    estado_momento,
    evaluar_dia,
    fuera_del_periodo,
)
from asistencia.dominio.evaluacion import Checada as ChecadaDia
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia, ReglasInvalidas
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import (
    AJUSTES_FALTA,
    ORDEN_HORARIO,
    AsignacionHorario,
    AsignacionPuesto,
    Empleado,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.personal.servicios import vigentes as vacaciones_vigentes
from asistencia.registros.models import Checada, Correccion

MAX_DIAS = 366
SIN_HORARIO = "Sin horario asignado para ese día."
SIN_REGLAS = "Sin reglas válidas para ese día."
HORARIO_INVALIDO = "El horario asignado no es válido."
CHECADAS_REPETIDAS = "Dos checadas del mismo tipo ese día: revisa las correcciones."


class PeriodoInvalido(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class DiaEmpleado:
    empleado_id: int
    fecha: date
    resultado: ResultadoDia | None
    estado: EstadoMomento | None
    error: str | None = None


def hoy_en(zona: str, ahora: datetime | None = None) -> date:
    return fecha_local(ahora or timezone.now(), ZoneInfo(zona))


def _leer_checadas(
    ids: list[int], desde: date, hasta: date
) -> tuple[dict[int, list[ChecadaOriginal]], dict[int, list[CorreccionDato]]]:
    """Checadas originales y correcciones de ``ids`` que tocan el periodo, con dos consultas."""
    # Un día de margen a cada lado: en otra zona horaria, la fecha cambia.
    margen = (desde - timedelta(days=1), hasta + timedelta(days=1))
    inicio = datetime.combine(margen[0], time.min, tzinfo=UTC)
    fin = datetime.combine(margen[1] + timedelta(days=1), time.min, tzinfo=UTC)
    # Las del rango, y las de fuera que una corrección trajo al rango: así un
    # día da lo mismo en un reporte semanal que en uno mensual.
    traidas = Correccion.objects.filter(
        empleado_id__in=ids,
        accion=AccionCorreccion.AJUSTAR_HORA,
        instante_corregido__range=(inicio, fin),
    ).values("checada_id")
    # Dos consultas en vez de un OR: así la del rango usa el índice
    # (empleado, fecha_local) y no recorre todo el historial.
    del_rango = Checada.objects.filter(empleado_id__in=ids, fecha_local__range=margen)
    campos = ("id", "empleado_id", "tipo", "registrada_en", "zona_horaria", "fuera_de_puesto")
    leidas = {c.pk: c for c in del_rango.only(*campos)}
    for c in Checada.objects.filter(empleado_id__in=ids, pk__in=traidas).only(*campos):
        leidas.setdefault(c.pk, c)
    originales: dict[int, list[ChecadaOriginal]] = defaultdict(list)
    for c in leidas.values():
        originales[c.empleado_id].append(
            ChecadaOriginal(
                str(c.pk),
                TipoChecada(c.tipo),
                c.registrada_en,
                ZoneInfo(c.zona_horaria),
                c.fuera_de_puesto,
            )
        )
    correcciones: dict[int, list[CorreccionDato]] = defaultdict(list)
    # Registros manuales del periodo (una subconsulta, no una lista de ids).
    manuales = Correccion.objects.filter(
        empleado_id__in=ids,
        accion=AccionCorreccion.AGREGAR,
        instante_corregido__range=(inicio, fin),
    ).values("id")
    for k in Correccion.objects.annotate(
        # El dueño es el de lo corregido, no el que se haya escrito.
        dueno=Coalesce("checada__empleado_id", "correccion_corregida__empleado_id", "empleado_id")
    ).filter(
        Q(checada__empleado_id__in=ids, checada__fecha_local__range=margen)
        | Q(checada__in=traidas)
        | Q(pk__in=manuales)
        | Q(correccion_corregida__in=manuales)
    ):
        corregida = k.checada_id or k.correccion_corregida_id
        correcciones[k.dueno].append(
            CorreccionDato(
                AccionCorreccion(k.accion),
                k.creada_en,
                None if corregida is None else str(corregida),
                None if k.tipo is None else TipoChecada(k.tipo),
                k.instante_corregido,
                id=str(k.pk),
                zona=None if k.zona_horaria is None else ZoneInfo(k.zona_horaria),
                fuera_de_puesto=bool(k.fuera_de_puesto),
            )
        )
    return originales, correcciones


_AJUSTE_POR_TIPO: dict[str, AjusteFalta | None] = {
    TipoMovimiento.FALTA_MARCADA: AjusteFalta.MARCADA,
    TipoMovimiento.FALTA_QUITADA: AjusteFalta.QUITADA,
    TipoMovimiento.FALTA_DESHECHA: None,
}


def ajustes_de_falta(
    ids: Iterable[int], desde: date, hasta: date
) -> dict[tuple[int, date], AjusteFalta]:
    """Ajuste vigente de cada (empleado, día) del periodo (P-019): el último que se
    guardó; "deshecho" vuelve a lo que dice el sistema. Una consulta."""
    vigentes: dict[tuple[int, date], AjusteFalta | None] = {}
    for empleado_id, fecha, tipo in (
        MovimientoEmpleado.objects.filter(
            empleado_id__in=list(ids), tipo__in=AJUSTES_FALTA, fecha__range=(desde, hasta)
        )
        .order_by("creada_en", "id")
        .values_list("empleado_id", "fecha", "tipo")
    ):
        vigentes[(empleado_id, fecha)] = _AJUSTE_POR_TIPO[tipo]
    return {k: v for k, v in vigentes.items() if v is not None}


def dias_por_ingreso(ids: Iterable[int], desde: date, hasta: date) -> set[tuple[int, date]]:
    """(empleado, día) agregados por correcciones de ingreso hacia atrás (D-157), en el
    periodo. Una consulta. Los anteriores al ingreso actual no se evalúan como trabajo."""
    salida: set[tuple[int, date]] = set()
    for empleado_id, inicio, anterior in MovimientoEmpleado.objects.filter(
        empleado_id__in=list(ids),
        tipo=TipoMovimiento.CAMBIO_INGRESO,
        fecha__lte=hasta,
        fecha_anterior__gt=desde,
    ).values_list("empleado_id", "fecha", "fecha_anterior"):
        dia = max(inicio, desde)
        while dia < anterior and dia <= hasta:
            salida.add((empleado_id, dia))
            dia += timedelta(days=1)
    return salida


def checadas_vigentes(empleado: Empleado, fecha: date) -> list[ChecadaDia]:
    """Checadas que valen hoy en ``fecha`` (ya con correcciones), sin evaluar el día.

    No depende del horario ni de las reglas: sirve para validar una corrección
    aun en un día que no se pudo calcular.
    """
    originales, correcciones = _leer_checadas([empleado.pk], fecha, fecha)
    zona = ZoneInfo(empleado.puesto.zona_horaria)
    por_dia = aplicar_correcciones(originales[empleado.pk], correcciones[empleado.pk], zona)
    return por_dia.get(fecha, [])


def dias_con_checadas(empleado: Empleado, desde: date, hasta: date) -> list[date]:
    """Días de ``desde`` a ``hasta`` con checadas vigentes (ya con correcciones y
    registros manuales): una baja no puede dejar checadas después de su fecha."""
    if hasta < desde:
        return []
    originales, correcciones = _leer_checadas([empleado.pk], desde, hasta)
    zona = ZoneInfo(empleado.puesto.zona_horaria)
    por_dia = aplicar_correcciones(originales[empleado.pk], correcciones[empleado.pk], zona)
    return sorted(f for f, checadas in por_dia.items() if checadas and desde <= f <= hasta)


def evaluar_periodo(
    empleados: Iterable[Empleado], desde: date, hasta: date, ahora: datetime | None = None
) -> dict[int, list[DiaEmpleado]]:
    """Días de ``desde`` a ``hasta`` (inclusive) de cada empleado, en la zona de su puesto.

    ``empleados`` debe traer su puesto cargado (``select_related("puesto")``).
    """
    if hasta < desde or (hasta - desde).days >= MAX_DIAS:
        raise PeriodoInvalido(f"El periodo debe ir en orden y durar a lo más {MAX_DIAS} días.")
    ahora = ahora or timezone.now()
    lista = list(empleados)
    ids = [e.pk for e in lista]
    if not ids:
        return {}
    originales, correcciones = _leer_checadas(ids, desde, hasta)
    asignaciones: dict[int, list[AsignacionHorario]] = defaultdict(list)
    for a in (
        AsignacionHorario.objects.filter(empleado_id__in=ids, vigente_desde__lte=hasta)
        .select_related("horario")
        .order_by(*ORDEN_HORARIO)
    ):
        asignaciones[a.empleado_id].append(a)
    vacaciones: dict[int, list[tuple[date, date]]] = defaultdict(list)
    for v in vacaciones_vigentes().filter(
        empleado_id__in=ids, primer_dia__lte=hasta, ultimo_dia__gte=desde
    ):
        vacaciones[v.empleado_id].append((v.primer_dia, v.ultimo_dia))
    reglas = _ReglasPorFecha(ConfiguracionReglas.objects.order_by(*ORDEN_REGLAS))
    ajustes = ajustes_de_falta(ids, desde, hasta)
    por_ingreso = dias_por_ingreso(ids, desde, hasta)
    puestos: dict[int, list[tuple[date, str]]] = defaultdict(list)
    for p in (
        AsignacionPuesto.objects.filter(empleado_id__in=ids, vigente_desde__lte=hasta)
        .order_by("vigente_desde", "creada_en")
        .values_list("empleado_id", "vigente_desde", "puesto__zona_horaria")
    ):
        puestos[p[0]].append((p[1], p[2]))

    salida: dict[int, list[DiaEmpleado]] = {}
    for e in lista:
        # Respaldo para registros manuales viejos sin zona (todos la guardan ya).
        zona = ZoneInfo(e.puesto.zona_horaria)
        por_dia = aplicar_correcciones(originales[e.pk], correcciones[e.pk], zona)
        dias = []
        fecha = desde
        while fecha <= hasta:
            # Cada día, en la zona del puesto que tenía ese día (D-106).
            del_dia = zona_del_dia(puestos[e.pk], fecha, zona)
            dias.append(
                _evaluar(
                    e,
                    fecha,
                    del_dia,
                    por_dia,
                    asignaciones[e.pk],
                    vacaciones[e.pk],
                    reglas,
                    ahora,
                    ajustes.get((e.pk, fecha)),
                    (e.pk, fecha) in por_ingreso,
                )
            )
            fecha += timedelta(days=1)
        salida[e.pk] = dias
    return salida


def zona_en(empleado: Empleado, fecha: date) -> ZoneInfo:
    """Zona del puesto que tenía la persona en ``fecha`` (D-106)."""
    historial = list(
        AsignacionPuesto.objects.filter(empleado=empleado, vigente_desde__lte=fecha)
        .order_by("vigente_desde", "creada_en")
        .values_list("vigente_desde", "puesto__zona_horaria")
    )
    return zona_del_dia(historial, fecha, ZoneInfo(empleado.puesto.zona_horaria))


def zona_del_dia(historial: list[tuple[date, str]], fecha: date, respaldo: ZoneInfo) -> ZoneInfo:
    """Zona del puesto vigente en ``fecha``; ``historial`` va por fecha y, en la misma
    fecha, por creación (vale la última). Sin historial, la del puesto actual."""
    vigente = None
    for desde, zona in historial:
        if desde > fecha:
            break
        vigente = zona
    return respaldo if vigente is None else ZoneInfo(vigente)


class _ReglasPorFecha:
    def __init__(self, versiones: Iterable[ConfiguracionReglas]) -> None:
        self._versiones = list(versiones)
        self._cache: dict[date, ReglasAsistencia | None] = {}

    def en(self, fecha: date) -> ReglasAsistencia | None:
        if fecha not in self._cache:
            vigente = None
            for v in self._versiones:
                if v.vigente_desde <= fecha:
                    vigente = v
            try:
                self._cache[fecha] = vigente.a_dominio() if vigente else None
            except ReglasInvalidas:
                self._cache[fecha] = None
        return self._cache[fecha]


def _evaluar(
    e: Empleado,
    fecha: date,
    zona: ZoneInfo,
    por_dia: dict[date, list[ChecadaDia]],
    asignaciones: list[AsignacionHorario],
    vacaciones: list[tuple[date, date]],
    reglas: _ReglasPorFecha,
    ahora: datetime,
    ajuste: AjusteFalta | None = None,
    por_ingreso: bool = False,
) -> DiaEmpleado:
    def error(texto: str) -> DiaEmpleado:
        return DiaEmpleado(e.pk, fecha, None, None, texto)

    checadas = por_dia.get(fecha, [])
    if not e.activo_en(fecha):
        # Sin exigir horario ni reglas: no se evalúa como día de trabajo.
        try:
            fuera = fuera_del_periodo(fecha, checadas, zona)
        except ChecadaRepetida:
            return error(CHECADAS_REPETIDAS)
        return DiaEmpleado(e.pk, fecha, fuera, estado_momento(fuera))
    regla = reglas.en(fecha)
    if regla is None:
        return error(SIN_REGLAS)
    asignacion = next((a for a in reversed(asignaciones) if a.vigente_desde <= fecha), None)
    if asignacion is None:
        return error(SIN_HORARIO)
    try:
        horario: Horario = asignacion.horario.a_dominio()
    except HorarioInvalido:
        return error(HORARIO_INVALIDO)
    en_vacaciones = any(a <= fecha <= b for a, b in vacaciones)
    try:
        r = evaluar_dia(
            fecha, checadas, horario, zona, regla, e.fecha_alta, e.fecha_baja, ahora, en_vacaciones
        )
    except ChecadaRepetida:
        return error(CHECADAS_REPETIDAS)
    if por_ingreso:
        r = aplicar_asistencia_por_ingreso(r)
    r = aplicar_ajuste_falta(r, ajuste)
    return DiaEmpleado(e.pk, fecha, r, estado_momento(r))
