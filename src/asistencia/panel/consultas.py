"""Lecturas del panel: filtros, empleados y su cálculo del día (parte 4).

Todo filtro llega del navegador y se valida aquí: lo que no es válido se
ignora (nunca llega a la consulta). El cálculo usa ``registros.calculo``,
que lee con un número fijo de consultas.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from datetime import date, datetime, timedelta

from django.db.models import Q, QuerySet

from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Ciudad, Empresa, Servicio, Zona
from asistencia.dominio.evaluacion import EstadoMomento, Horario, HorarioInvalido
from asistencia.dominio.identificacion import LONGITUD_MAXIMA, normalizar_nombre
from asistencia.panel.presentacion import ERROR
from asistencia.personal.models import ORDEN_HORARIO, AsignacionHorario, Empleado, TipoEmpleado
from asistencia.registros.calculo import DiaEmpleado, evaluar_periodo, hoy_en

# Zona de la fecha y la hora que muestra el panel arriba. El día de cada persona
# es siempre el de su puesto: cerca de la medianoche, un puesto en otra zona
# puede ir ya en el día siguiente o seguir en el anterior.
ZONA_PANEL = "America/Mexico_City"
PRIMERA_FECHA = date(2020, 1, 1)
_FECHA = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")
_MES = re.compile(r"\A\d{4}-\d{2}\Z")
_ID = re.compile(r"\A[1-9][0-9]{0,8}\Z")


@dataclass(frozen=True, slots=True)
class Filtros:
    nombre: str = ""
    tipo: str = ""
    empresa: int | None = None
    zona: int | None = None
    ciudad: int | None = None
    servicio: int | None = None

    def como_query(self) -> dict[str, str]:
        """Solo los filtros puestos, para armar enlaces.

        La empresa no va: la pone el selector de arriba, guardado en la sesión
        (D-161), y no se quita con "Quitar filtros".
        """
        return {
            f.name: str(getattr(self, f.name))
            for f in fields(self)
            if f.name != "empresa" and getattr(self, f.name) not in ("", None)
        }

    @property
    def vacios(self) -> bool:
        return not self.como_query()


def _id(valor: str | None) -> int | None:
    return int(valor) if valor and _ID.match(valor) else None


def leer_filtros(datos: Mapping[str, str], *, empresa: int | None) -> Filtros:
    """Filtros de la página; la empresa es la del selector de arriba (D-161), nunca
    la de la dirección."""
    tipo = datos.get("tipo", "")
    return Filtros(
        nombre=" ".join(datos.get("nombre", "").split())[:LONGITUD_MAXIMA],
        tipo=tipo if tipo in TipoEmpleado.values else "",
        empresa=empresa,
        zona=_id(datos.get("zona")),
        ciudad=_id(datos.get("ciudad")),
        servicio=_id(datos.get("servicio")),
    )


def leer_fecha(valor: str | None, maximo: date) -> tuple[date | None, str]:
    """Fecha elegida (``None`` = hoy en cada puesto) y el aviso si no se pudo usar.

    Una fecha pedida se muestra tal cual, aunque coincida con hoy. ``maximo`` es el
    día más adelantado entre las zonas que puede tener un puesto (``ZONAS_HORARIAS_MX``),
    haya o no puestos en ellas: donde ese día aún no llega, se ve "Por llegar".
    """
    if not valor:
        return None, ""
    if not _FECHA.match(valor):
        return None, "La fecha no es válida; se muestra hoy."
    try:
        f = date.fromisoformat(valor)
    except ValueError:
        return None, "La fecha no es válida; se muestra hoy."
    if f > maximo:
        return None, "Esa fecha todavía no llega; se muestra hoy."
    if f < PRIMERA_FECHA:
        return None, "La fecha es demasiado antigua; se muestra hoy."
    return f, ""


def leer_mes(valor: str | None, hoy: date) -> tuple[int, int]:
    if valor and _MES.match(valor):
        año, mes = int(valor[:4]), int(valor[5:])
        if 1 <= mes <= 12 and PRIMERA_FECHA.year <= año and (año, mes) <= (hoy.year, hoy.month):
            return año, mes
    return hoy.year, hoy.month


def base() -> QuerySet[Empleado]:
    return Empleado.objects.select_related("empresa", "puesto__servicio__ciudad__zona")


def filtrar(qs: QuerySet[Empleado], f: Filtros) -> QuerySet[Empleado]:
    # Cada palabra del nombre, sin acentos ni orden (como al identificarse).
    for palabra in normalizar_nombre(f.nombre).split():
        qs = qs.filter(nombre_normalizado__contains=palabra)
    if f.tipo:
        qs = qs.filter(tipo=f.tipo)
    if f.empresa:
        qs = qs.filter(empresa_id=f.empresa)
    if f.zona:
        qs = qs.filter(puesto__servicio__ciudad__zona_id=f.zona)
    if f.ciudad:
        qs = qs.filter(puesto__servicio__ciudad_id=f.ciudad)
    if f.servicio:
        qs = qs.filter(puesto__servicio_id=f.servicio)
    return qs


def activos_entre(qs: QuerySet[Empleado], desde: date, hasta: date) -> QuerySet[Empleado]:
    return qs.filter(fecha_alta__lte=hasta).filter(
        Q(fecha_baja__isnull=True) | Q(fecha_baja__gte=desde)
    )


def hoy_panel(ahora: datetime) -> date:
    return hoy_en(ZONA_PANEL, ahora)


def evaluar_hoy(empleados: Iterable[Empleado], ahora: datetime) -> dict[int, DiaEmpleado]:
    """El día de hoy de cada uno, en la zona de su puesto."""
    por_zona: dict[str, list[Empleado]] = defaultdict(list)
    for e in empleados:
        por_zona[e.puesto.zona_horaria].append(e)
    salida: dict[int, DiaEmpleado] = {}
    for zona, lista in por_zona.items():
        hoy = hoy_en(zona, ahora)
        salida.update({k: v[0] for k, v in evaluar_periodo(lista, hoy, hoy, ahora).items()})
    return salida


def hoy_en_zona(zona: str, ahora: datetime) -> date:
    return hoy_en(zona, ahora)


def hoy_mas_adelantado(ahora: datetime) -> date:
    """El día más adelantado entre las zonas que puede tener un puesto."""
    return max(hoy_en(z, ahora) for z, _ in ZONAS_HORARIAS_MX)


def ultimo_dia_cerrado(empleados: Iterable[Empleado], ahora: datetime) -> date:
    """El último día que ya cerró en el puesto de todos (en la zona más atrasada)."""
    zonas = {e.puesto.zona_horaria for e in empleados} or {ZONA_PANEL}
    return min(hoy_en(z, ahora) for z in zonas) - timedelta(days=1)


def evaluar_periodo_lista(
    empleados: Iterable[Empleado], desde: date, hasta: date, ahora: datetime
) -> list[DiaEmpleado]:
    """Todos los días de todos, en una lista; vacía si el periodo no tiene días."""
    if hasta < desde:
        return []
    return [d for dias in evaluar_periodo(empleados, desde, hasta, ahora).values() for d in dias]


def evaluar_fecha(
    empleados: Iterable[Empleado], fecha: date, ahora: datetime
) -> dict[int, DiaEmpleado]:
    return {k: v[0] for k, v in evaluar_periodo(empleados, fecha, fecha, ahora).items()}


def valor_estado(d: DiaEmpleado) -> str:
    return ERROR if d.error or d.estado is None else str(d.estado)


def cuenta(d: DiaEmpleado) -> bool:
    """Si el día es de trabajo del empleado (dentro de su alta y su baja) o no se pudo calcular."""
    return d.error is not None or d.estado is not EstadoMomento.NO_APLICA


def horarios_en(fechas: Mapping[int, date]) -> dict[int, Horario | None]:
    """Horario vigente de cada empleado en su fecha. ``None`` = sin horario o no válido."""
    if not fechas:
        return {}
    salida: dict[int, Horario | None] = dict.fromkeys(fechas)
    for a in (
        AsignacionHorario.objects.filter(
            empleado_id__in=list(fechas), vigente_desde__lte=max(fechas.values())
        )
        .select_related("horario")
        .order_by("empleado_id", *ORDEN_HORARIO)
    ):
        if a.vigente_desde <= fechas[a.empleado_id]:
            try:
                salida[a.empleado_id] = a.horario.a_dominio()
            except HorarioInvalido:
                salida[a.empleado_id] = None
    return salida


def horarios_por_fecha(empleado_id: int, fechas: Iterable[date]) -> dict[date, Horario | None]:
    """Horario vigente de un empleado en cada fecha, con una sola consulta."""
    fechas = sorted(fechas)
    salida: dict[date, Horario | None] = dict.fromkeys(fechas)
    if not fechas:
        return salida
    asignaciones = list(
        AsignacionHorario.objects.filter(empleado_id=empleado_id, vigente_desde__lte=fechas[-1])
        .select_related("horario")
        .order_by(*ORDEN_HORARIO)
    )
    for f in fechas:
        vigente = next((a for a in reversed(asignaciones) if a.vigente_desde <= f), None)
        if vigente is not None:
            try:
                salida[f] = vigente.horario.a_dominio()
            except HorarioInvalido:
                salida[f] = None
    return salida


@dataclass(frozen=True, slots=True)
class Opciones:
    empresas: list[Empresa]
    zonas: list[Zona]
    ciudades: list[Ciudad]
    servicios: list[Servicio]
    tipos: list[tuple[str, str]]


def opciones() -> Opciones:
    return Opciones(
        list(Empresa.objects.all()),
        list(Zona.objects.all()),
        list(Ciudad.objects.select_related("zona")),
        list(Servicio.objects.select_related("ciudad__zona")),
        list(TipoEmpleado.choices),
    )


def dias_del_mes(año: int, mes: int) -> list[date]:
    primero = date(año, mes, 1)
    siguiente = date(año + mes // 12, mes % 12 + 1, 1)
    return [primero + timedelta(days=i) for i in range((siguiente - primero).days)]
