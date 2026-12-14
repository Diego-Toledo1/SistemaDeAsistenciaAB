"""Contenido de un reporte de asistencia (parte 9a, D-068, D-079, D-090, D-136).

Arma, ya en palabras, lo que va en el reporte de una empresa en una zona, ciudad
o servicio durante un periodo. La vista previa del panel, y después el Excel y
el PDF (9c), salen de aquí, así que dicen lo mismo.

- Cada día va con el puesto que la persona tenía ese día (D-106): si cambió de
  servicio a media semana, cada parte sale en el reporte de su lugar.
- Solo días cerrados: un día en curso cambiaría después de exportarlo.
- Los días fuera de su alta y su baja no salen.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum, StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from django.db.models import Q

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dominio.evaluacion import AjusteFalta, Incidencia, ResultadoDia, SituacionDia
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.periodos import Periodo, TipoPeriodo, parte_cerrada
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.personal.models import (
    AJUSTES_FALTA,
    AsignacionPuesto,
    Empleado,
    MovimientoEmpleado,
    TipoEmpleado,
)
from asistencia.registros.calculo import DiaEmpleado, evaluar_periodo, hoy_en

NOTA_ZONA = (
    "Cada día se cuenta en la hora local de su puesto y cierra a la medianoche de su puesto. "
    "Las horas de cada checada van en la zona horaria donde se hizo. La fecha y hora en que "
    "se generó el reporte son las del centro del país (Ciudad de México)."
)
_ZONA_PANEL = ZoneInfo(q.ZONA_PANEL)
_COMIDA = frozenset(
    {
        Incidencia.COMIDA_SIN_MARCAR,
        Incidencia.COMIDA_SIN_REGRESO,
        Incidencia.COMIDA_CORTA,
        Incidencia.COMIDA_LARGA,
    }
)


class Nivel(StrEnum):
    ZONA = "zona"
    CIUDAD = "ciudad"
    SERVICIO = "servicio"


NIVELES: dict[Nivel, str] = {Nivel.ZONA: "Zona", Nivel.CIUDAD: "Ciudad", Nivel.SERVICIO: "Servicio"}

PERIODOS: dict[TipoPeriodo, str] = {
    TipoPeriodo.DIARIO: "Diario",
    TipoPeriodo.SEMANAL: "Semanal",
    TipoPeriodo.MENSUAL: "Mensual",
    TipoPeriodo.ANUAL: "Anual",
}


@dataclass(frozen=True, slots=True)
class Alcance:
    nivel: Nivel
    id: int
    texto: str  # "INEGI, Cuernavaca, Morelos"

    @property
    def nivel_texto(self) -> str:
        return NIVELES[self.nivel]


def alcance_de(nivel: Nivel, pk: int) -> Alcance | None:
    """El lugar del reporte, o ``None`` si no existe."""
    if nivel is Nivel.ZONA:
        z = Zona.objects.filter(pk=pk).first()
        return None if z is None else Alcance(nivel, pk, z.nombre)
    if nivel is Nivel.CIUDAD:
        c = Ciudad.objects.select_related("zona").filter(pk=pk).first()
        return None if c is None else Alcance(nivel, pk, f"{c.nombre}, {c.zona.nombre}")
    s = Servicio.objects.select_related("ciudad__zona").filter(pk=pk).first()
    if s is None:
        return None
    return Alcance(nivel, pk, f"{s.nombre}, {s.ciudad.nombre}, {s.ciudad.zona.nombre}")


def _puestos_del_alcance(a: Alcance) -> dict[int, Puesto]:
    filtro = {
        Nivel.ZONA: "servicio__ciudad__zona_id",
        Nivel.CIUDAD: "servicio__ciudad_id",
        Nivel.SERVICIO: "servicio_id",
    }[a.nivel]
    return {
        x.pk: x
        for x in Puesto.objects.select_related("servicio__ciudad__zona").filter(**{filtro: a.id})
    }


@dataclass(frozen=True, slots=True)
class Resumen:
    """Cuentas de varios días. ``laborales`` son los días que debía trabajar."""

    laborales: int = 0
    asistencias: int = 0
    faltas: int = 0
    retardos: int = 0
    salidas_faltantes: int = 0
    comida: int = 0  # días con alguna incidencia de comida
    vacaciones: int = 0
    sin_calcular: int = 0

    def __add__(self, otro: Resumen) -> Resumen:
        return Resumen(
            *(
                getattr(self, f) + getattr(otro, f)
                for f in (
                    "laborales",
                    "asistencias",
                    "faltas",
                    "retardos",
                    "salidas_faltantes",
                    "comida",
                    "vacaciones",
                    "sin_calcular",
                )
            )
        )


def resumen_dia(d: DiaEmpleado) -> Resumen:
    r = d.resultado
    if r is None:
        return Resumen(sin_calcular=1)
    return Resumen(
        laborales=int(r.esperado),
        asistencias=int(r.esperado and r.asistio),
        faltas=int(Incidencia.FALTA in r.incidencias),
        retardos=int(Incidencia.RETARDO in r.incidencias),
        salidas_faltantes=int(Incidencia.SALIDA_FALTANTE in r.incidencias),
        comida=int(bool(r.incidencias & _COMIDA)),
        vacaciones=int(r.vacaciones),
    )


@dataclass(frozen=True, slots=True)
class DiaReporte:
    fecha: date
    fecha_texto: str
    entrada: str
    comida: str  # "Sí, 12:00 p.m. a 1:00 p.m." o "No"
    salida: str
    con_incidencias: bool  # la casilla sí o no (D-068)
    incidencias: tuple[str, ...]
    observaciones: tuple[str, ...]
    ubicacion: str


@dataclass(frozen=True, slots=True)
class MesReporte:
    """Un mes del reporte anual: de una persona, o de todos (``personas``)."""

    texto: str
    resumen: Resumen
    personas: int = 0  # en el resumen general: quienes trabajaron ahí ese mes
    pendiente: bool = False  # el mes todavía no tiene días cerrados


SIN_CALCULAR = "SIN_CALCULAR"


@dataclass(frozen=True, slots=True)
class Anomalia:
    """Un día con la casilla de incidencias en "Sí" (lo que se verifica, 9b)."""

    fecha: date
    codigos: tuple[str, ...]  # valores de ``Incidencia``, o ``SIN_CALCULAR``
    texto: str  # "Retardo, Comida corta"

    @property
    def claves(self) -> tuple[str, ...]:
        """Cada anomalía del día: "2026-12-02:RETARDO"."""
        return tuple(f"{self.fecha.isoformat()}:{c}" for c in self.codigos)


def _anomalia(d: DiaEmpleado) -> Anomalia | None:
    r = d.resultado
    if r is None:
        return Anomalia(d.fecha, (SIN_CALCULAR,), "No se pudo calcular")
    if not r.incidencias:
        return None
    codigos = tuple(i.value for i in Incidencia if i in r.incidencias)
    return Anomalia(d.fecha, codigos, ", ".join(p.incidencias_texto(r)))


@dataclass(slots=True)
class PersonaReporte:
    empleado_id: int
    nombre: str
    tipo: str
    puesto: str  # el puesto actual dentro del lugar del reporte, o el último que tuvo en él
    dias: list[DiaReporte] = field(default_factory=list)
    meses: list[MesReporte] = field(default_factory=list)
    resumen: Resumen = field(default_factory=Resumen)
    anomalias: list[Anomalia] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Reporte:
    empresa: str
    alcance: Alcance
    periodo: Periodo  # el pedido
    cubierto: Periodo | None  # los días ya cerrados; ``None`` si ninguno
    generado_en: datetime
    personas: list[PersonaReporte]
    resumen: Resumen
    # Reporte anual: los 12 meses con la información de todos (D-138).
    meses: list[MesReporte] = field(default_factory=list)

    @property
    def anual(self) -> bool:
        return self.periodo.tipo is TipoPeriodo.ANUAL

    @property
    def incompleto(self) -> bool:
        return self.cubierto is not None and self.cubierto.hasta < self.periodo.hasta

    @property
    def huella(self) -> str:
        """Resumen del contenido, sin la hora en que se generó (9b).

        Si una checada se corrige o cierra un día más, cambia; así se sabe si lo
        que se verificó sigue siendo lo que se va a exportar.
        """
        return huella_de(
            {
                "empresa": self.empresa,
                "alcance": self.alcance,
                "periodo": self.periodo,
                "cubierto": self.cubierto,
                "personas": self.personas,
                "resumen": self.resumen,
                "meses": self.meses,
            }
        )

    @property
    def generado_texto(self) -> str:
        return momento_texto(self.generado_en)


# Sube si cambia la forma de calcular la huella (no el contenido): así una
# verificación vieja no se confunde con una nueva.
VERSION_HUELLA = "v1"


def _canonico(x: Any) -> Any:
    """Solo datos: fechas en ISO, enumeraciones por su valor, objetos por campo."""
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _canonico(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, Enum):
        return x.value
    if isinstance(x, (date, datetime)):
        return x.isoformat()
    if isinstance(x, dict):
        return {str(k): _canonico(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_canonico(v) for v in x]
    if x is None or isinstance(x, (str, int, float, bool)):
        return x
    raise TypeError(f"La huella no sabe leer {type(x).__name__}")


def huella_de(contenido: Any) -> str:
    """SHA-256 de una forma canónica del contenido (JSON con llaves ordenadas).

    No depende de la versión de Python, del orden de los campos ni del proceso.
    """
    texto = json.dumps(
        _canonico(contenido), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return f"{VERSION_HUELLA}:" + hashlib.sha256(texto.encode()).hexdigest()


def fecha_completa(f: date) -> str:
    """Miércoles 2 de diciembre de 2026."""
    return f"{p.fecha_larga(f)} de {f.year}"


def momento_texto(instante: datetime) -> str:
    """Miércoles 2 de diciembre de 2026, 4:05 p.m. (hora del centro)."""
    g = instante.astimezone(_ZONA_PANEL)
    return f"{fecha_completa(g.date())}, {p.hora_12(g)}"


def periodo_texto(periodo: Periodo) -> str:
    if periodo.tipo is TipoPeriodo.DIARIO:
        return fecha_completa(periodo.desde)
    if periodo.tipo is TipoPeriodo.MENSUAL:
        return p.mes_texto(periodo.desde.year, periodo.desde.month)
    if periodo.tipo is TipoPeriodo.ANUAL:
        return f"Año {periodo.desde.year}"
    return f"Del {fecha_completa(periodo.desde).lower()} al {fecha_completa(periodo.hasta).lower()}"


def _ubicacion(x: Puesto) -> str:
    s = x.servicio
    return f"{x.nombre}, {s.nombre}, {s.ciudad.nombre}, {s.ciudad.zona.nombre}"


def _puesto_del_dia(historial: list[tuple[date, int]], fecha: date, actual: int) -> int:
    """Mismo criterio que ``calculo.zona_del_dia``: vale la última asignación hasta ``fecha``."""
    vigente = None
    for desde, puesto in historial:
        if desde > fecha:
            break
        vigente = puesto
    return actual if vigente is None else vigente


def _dentro(e: Empleado, periodo: Periodo) -> tuple[date, date]:
    """Los días del periodo dentro de su alta y su baja (puede quedar vacío)."""
    desde = max(periodo.desde, e.fecha_alta)
    hasta = periodo.hasta if e.fecha_baja is None else min(periodo.hasta, e.fecha_baja)
    return desde, hasta


def _tiene_dias_en(
    historial: list[tuple[date, int]],
    actual: int,
    rango: tuple[date, date],
    puestos: Mapping[int, Puesto],
) -> bool:
    """Si algún día de ``rango`` su puesto (según ``_puesto_del_dia``) es del lugar."""
    desde, hasta = rango
    if hasta < desde:
        return False
    # Tramos: (primer día, puesto); antes del primero vale el actual.
    tramos: list[tuple[date, int]] = [(date.min, actual)]
    for inicio, puesto in historial:
        if tramos[-1][0] == inicio:
            tramos[-1] = (inicio, puesto)  # misma fecha: vale la creada después
        else:
            tramos.append((inicio, puesto))
    for i, (inicio, puesto) in enumerate(tramos):
        fin = tramos[i + 1][0] - timedelta(days=1) if i + 1 < len(tramos) else date.max
        if puesto in puestos and inicio <= hasta and fin >= desde:
            return True
    return False


def _dia(
    d: DiaEmpleado,
    zona_puesto: ZoneInfo,
    ubicacion: str,
    ajuste_en: datetime | None,
) -> DiaReporte:
    r = d.resultado
    m = p.marcas(r, zona_puesto)

    def hora(tipo: TipoChecada) -> str:
        marca = m.get(tipo)
        if marca is None:
            return p.sin_marca(r, tipo)
        return marca.texto + (" (corregida)" if marca.corregida else "")

    comer, volver = m.get(TipoChecada.SALIDA_COMIDA), m.get(TipoChecada.REGRESO_COMIDA)
    if comer is None and volver is not None:
        comida = f"Sin salida a comer; regreso a las {hora(TipoChecada.REGRESO_COMIDA)}"
    elif comer is None and r is not None and r.por_ingreso and r.falta is None:
        comida = "Sí, según horario"
    elif comer is None:
        # Sin calcular, descanso o vacaciones: no se sabe o no aplica; no es un "No".
        sin = p.sin_marca(r)
        comida = sin if sin in ("Sin calcular", "Descanso", "Vacaciones") else "No"
    else:
        comida = f"Sí, {hora(TipoChecada.SALIDA_COMIDA)}" + (
            f" a {hora(TipoChecada.REGRESO_COMIDA)}" if volver else ", sin regreso"
        )
    observaciones = _observaciones(d, r, ajuste_en)
    incidencias = tuple(p.incidencias_texto(r))
    return DiaReporte(
        fecha=d.fecha,
        fecha_texto=fecha_completa(d.fecha),
        entrada=hora(TipoChecada.ENTRADA),
        comida=comida,
        salida=hora(TipoChecada.SALIDA),
        con_incidencias=bool(incidencias) or d.error is not None,
        incidencias=incidencias,
        observaciones=observaciones,
        ubicacion=ubicacion,
    )


def _observaciones(
    d: DiaEmpleado, r: ResultadoDia | None, ajuste_en: datetime | None
) -> tuple[str, ...]:
    salida: list[str] = []
    if r is None:
        return (f"No se pudo calcular: {d.error}",)
    if r.vacaciones:
        salida.append("Vacaciones.")
    elif r.situacion is SituacionDia.DESCANSO:
        salida.append("Día de descanso.")
    elif not r.dia_laboral and r.checadas:
        salida.append("Checó en su día de descanso.")
    if r.falta is not None and ajuste_en is not None:
        cuando = ajuste_en.astimezone(_ZONA_PANEL)
        que = "Falta marcada" if r.falta is AjusteFalta.MARCADA else "Falta quitada"
        salida.append(
            f"{que} por un administrador; registrado el {fecha_completa(cuando.date()).lower()}"
            f" a las {p.hora_12(cuando)}."
        )
    if any(c.corregida for c in r.checadas):
        salida.append("Lleva horas corregidas o registradas por un administrador.")
    if r.por_ingreso and r.falta is None:
        salida.append(
            "Asistencia por corrección de la fecha de ingreso, sin checadas"
            " (registrada por un administrador)."
        )
    return tuple(salida)


def _momentos_de_ajuste(
    ids: list[int], desde: date, hasta: date
) -> dict[tuple[int, date], datetime]:
    """Cuándo se guardó el último ajuste de falta de cada (empleado, día)."""
    salida: dict[tuple[int, date], datetime] = {}
    for empleado_id, fecha, creada_en in (
        MovimientoEmpleado.objects.filter(
            empleado_id__in=ids, tipo__in=AJUSTES_FALTA, fecha__range=(desde, hasta)
        )
        .order_by("creada_en", "id")
        .values_list("empleado_id", "fecha", "creada_en")
    ):
        salida[(empleado_id, fecha)] = creada_en
    return salida


def armar(
    empresa: Empresa,
    alcance: Alcance,
    periodo: Periodo,
    ahora: datetime,
    *,
    empleado_id: int | None = None,
) -> Reporte:
    """El reporte con los días ya cerrados del periodo. Un número fijo de consultas.

    Con ``empleado_id``, solo la parte de esa persona (marcar su revisión, 9b):
    su contenido es el mismo que en el reporte completo.
    """
    puestos = _puestos_del_alcance(alcance)
    base = q.base().filter(empresa=empresa)
    if empleado_id is not None:
        base = base.filter(pk=empleado_id)
    candidatos = list(
        q.activos_entre(
            base.filter(
                Q(puesto_id__in=list(puestos))
                | Q(puestos__puesto_id__in=list(puestos), puestos__vigente_desde__lte=periodo.hasta)
            ),
            periodo.desde,
            periodo.hasta,
        )
        .distinct()
        .order_by("nombre_normalizado", "pk")
    )
    # Un día del lugar es de uno de sus puestos: basta con sus zonas.
    zonas = {x.zona_horaria for x in puestos.values()}
    ultimo = min((hoy_en(z, ahora) for z in zonas), default=q.hoy_panel(ahora)) - timedelta(days=1)
    cubierto = parte_cerrada(periodo, ultimo)
    if cubierto is None or not candidatos:
        return Reporte(empresa.nombre, alcance, periodo, cubierto, ahora, [], Resumen())

    historial: dict[int, list[tuple[date, int]]] = defaultdict(list)
    for de_quien, desde, puesto_id in (
        AsignacionPuesto.objects.filter(
            empleado_id__in=[e.pk for e in candidatos], vigente_desde__lte=cubierto.hasta
        )
        .order_by("vigente_desde", "creada_en")
        .values_list("empleado_id", "vigente_desde", "puesto_id")
    ):
        historial[de_quien].append((desde, puesto_id))
    # Solo quienes tienen algún día de trabajo en el lugar: no se calcula a quien
    # estuvo ahí hace años.
    candidatos = [
        e
        for e in candidatos
        if _tiene_dias_en(historial[e.pk], e.puesto_id, _dentro(e, cubierto), puestos)
    ]
    ids = [e.pk for e in candidatos]
    if not ids:
        return Reporte(empresa.nombre, alcance, periodo, cubierto, ahora, [], Resumen())
    dias = evaluar_periodo(candidatos, cubierto.desde, cubierto.hasta, ahora)
    ajustes = _momentos_de_ajuste(ids, cubierto.desde, cubierto.hasta)
    tipos = dict(TipoEmpleado.choices)

    personas: list[PersonaReporte] = []
    total = Resumen()
    general: dict[tuple[int, int], Resumen] = defaultdict(Resumen)
    quienes: dict[tuple[int, int], int] = defaultdict(int)
    for e in candidatos:
        persona = PersonaReporte(e.pk, e.nombre_completo, tipos.get(e.tipo, e.tipo), "")
        por_mes: dict[tuple[int, int], Resumen] = defaultdict(Resumen)
        ultimo_puesto: Puesto | None = None
        for d in dias[e.pk]:
            puesto_id = _puesto_del_dia(historial[e.pk], d.fecha, e.puesto_id)
            # Fuera de su alta y su baja, o en otro lugar ese día: no es de este reporte.
            if puesto_id not in puestos or not e.activo_en(d.fecha):
                continue
            ultimo_puesto = puestos[puesto_id]
            resumen = resumen_dia(d)
            persona.resumen += resumen
            if (anomalia := _anomalia(d)) is not None:
                persona.anomalias.append(anomalia)
            if periodo.tipo is TipoPeriodo.ANUAL:
                por_mes[(d.fecha.year, d.fecha.month)] += resumen
                continue
            persona.dias.append(
                _dia(
                    d,
                    ZoneInfo(ultimo_puesto.zona_horaria),
                    _ubicacion(ultimo_puesto),
                    ajustes.get((e.pk, d.fecha)),
                )
            )
        if ultimo_puesto is None:
            continue
        persona.puesto = _ubicacion(ultimo_puesto)
        persona.meses = [MesReporte(p.mes_texto(a, m), r) for (a, m), r in sorted(por_mes.items())]
        for mes, r in por_mes.items():
            general[mes] += r
            quienes[mes] += 1
        total += persona.resumen
        personas.append(persona)
    meses = []
    if periodo.tipo is TipoPeriodo.ANUAL:
        año = periodo.desde.year
        meses = [
            MesReporte(
                p.mes_texto(año, m),
                general[(año, m)],
                quienes[(año, m)],
                pendiente=date(año, m, 1) > cubierto.hasta,
            )
            for m in range(1, 13)
        ]
    return Reporte(empresa.nombre, alcance, periodo, cubierto, ahora, personas, total, meses)
