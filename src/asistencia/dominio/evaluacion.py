"""Evaluación de un día de trabajo: retardo, falta, salida faltante y comida.

Las reglas llegan como ``ReglasAsistencia``; nada está fijo aquí. Supuestos
vigentes (se pueden cambiar cuando el jefe apruebe):

- Solo turnos de día (D-026): la jornada pertenece a la fecha local del puesto.
- Los minutos se cuentan como se ven en el reloj, truncando segundos (D-027).
- El día de la baja todavía cuenta como día del empleado; el siguiente ya no.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum
from zoneinfo import ZoneInfo

from asistencia.dominio.jornada import TipoChecada, estado_jornada
from asistencia.dominio.reglas import ReglasAsistencia
from asistencia.dominio.tiempo import fecha_local, fin_del_dia, minutos_entre

MINUTOS_POR_DIA = 24 * 60


class HorarioInvalido(ValueError):
    """El horario no es válido (p. ej. cruza la medianoche, D-026)."""


class ChecadaFueraDeDia(ValueError):
    """Se pasó una checada que no pertenece a la fecha evaluada."""


@dataclass(frozen=True, slots=True)
class Horario:
    hora_entrada: time
    duracion_min: int

    def __post_init__(self) -> None:
        if self.hora_entrada.tzinfo is not None:
            raise HorarioInvalido("La hora de entrada es hora local, sin zona.")
        if self.duracion_min <= 0:
            raise HorarioInvalido("La duración debe ser positiva.")
        inicio = self.hora_entrada.hour * 60 + self.hora_entrada.minute
        if inicio + self.duracion_min > MINUTOS_POR_DIA:
            raise HorarioInvalido(
                "Solo hay turnos de día: el horario no puede cruzar la medianoche."
            )


@dataclass(frozen=True, slots=True)
class Checada:
    tipo: TipoChecada
    instante: datetime
    # Se checó en un celular de otro puesto (D-028).
    fuera_de_puesto: bool = False


class Incidencia(StrEnum):
    FALTA = "FALTA"
    RETARDO = "RETARDO"
    SALIDA_FALTANTE = "SALIDA_FALTANTE"
    COMIDA_SIN_MARCAR = "COMIDA_SIN_MARCAR"
    COMIDA_SIN_REGRESO = "COMIDA_SIN_REGRESO"
    COMIDA_CORTA = "COMIDA_CORTA"
    COMIDA_LARGA = "COMIDA_LARGA"
    FUERA_DE_PUESTO = "FUERA_DE_PUESTO"


class SituacionDia(StrEnum):
    NO_APLICA = "NO_APLICA"  # antes del alta o después de la baja
    DESCANSO = "DESCANSO"  # día no laboral sin checadas
    EN_CURSO = "EN_CURSO"  # el día todavía no termina
    CERRADO = "CERRADO"


@dataclass(frozen=True, slots=True)
class ResultadoEntrada:
    minutos_tarde: int
    retardo: bool


@dataclass(frozen=True, slots=True)
class ResultadoDia:
    fecha: date
    situacion: SituacionDia
    dia_laboral: bool
    entrada: ResultadoEntrada | None
    minutos_comida: int | None
    incidencias: frozenset[Incidencia]


def evaluar_entrada(
    entrada: datetime, horario: Horario, zona: ZoneInfo, reglas: ReglasAsistencia
) -> ResultadoEntrada:
    """Retardo si la entrada es más de ``tolerancia`` minutos tarde.

    Con tolerancia 15 y entrada a las 07:00: 07:15 a tiempo, 07:16 retardo.
    """
    programada = datetime.combine(fecha_local(entrada, zona), horario.hora_entrada, tzinfo=zona)
    tarde = max(0, minutos_entre(programada, entrada, zona))
    return ResultadoEntrada(minutos_tarde=tarde, retardo=tarde > reglas.tolerancia_entrada_min)


def evaluar_comida(
    salida_comida: datetime | None,
    regreso_comida: datetime | None,
    zona: ZoneInfo,
    reglas: ReglasAsistencia,
) -> tuple[int | None, Incidencia | None]:
    """Duración de la comida en minutos y la incidencia, si la hay (regla B)."""
    if salida_comida is None:
        return None, Incidencia.COMIDA_SIN_MARCAR
    if regreso_comida is None:
        return None, Incidencia.COMIDA_SIN_REGRESO
    minutos = minutos_entre(salida_comida, regreso_comida, zona)
    if minutos < reglas.duracion_comida_min - reglas.tolerancia_comida_min:
        return minutos, Incidencia.COMIDA_CORTA
    if minutos > reglas.duracion_comida_min + reglas.tolerancia_comida_min:
        return minutos, Incidencia.COMIDA_LARGA
    return minutos, None


def evaluar_dia(
    fecha: date,
    checadas: Sequence[Checada],
    horario: Horario,
    zona: ZoneInfo,
    reglas: ReglasAsistencia,
    fecha_alta: date,
    fecha_baja: date | None,
    ahora: datetime,
) -> ResultadoDia:
    """Evalúa un día de un empleado en la zona horaria de su puesto.

    ``checadas`` son las del día (ya con correcciones aplicadas). Las
    incidencias que dependen de que el día termine (falta, salida faltante,
    comida sin marcar) solo aparecen cuando ``ahora`` ya pasó la medianoche
    local del día evaluado.
    """
    ordenadas = sorted(checadas, key=lambda c: c.instante)
    for c in ordenadas:
        if fecha_local(c.instante, zona) != fecha:
            raise ChecadaFueraDeDia(
                f"Checada del {fecha_local(c.instante, zona)} en el día {fecha}."
            )
    estado_jornada([c.tipo for c in ordenadas])  # valida el orden

    laboral = reglas.es_dia_laboral(fecha)
    activo = fecha >= fecha_alta and (fecha_baja is None or fecha <= fecha_baja)
    if not activo and not ordenadas:
        return ResultadoDia(fecha, SituacionDia.NO_APLICA, laboral, None, None, frozenset())

    cerrado = ahora >= fin_del_dia(fecha, zona)
    situacion = SituacionDia.CERRADO if cerrado else SituacionDia.EN_CURSO
    por_tipo = {c.tipo: c.instante for c in ordenadas}
    incidencias: set[Incidencia] = set()

    entrada = por_tipo.get(TipoChecada.ENTRADA)
    if entrada is None:
        if not laboral:
            return ResultadoDia(fecha, SituacionDia.DESCANSO, laboral, None, None, frozenset())
        if cerrado:
            incidencias.add(Incidencia.FALTA)
        return ResultadoDia(fecha, situacion, laboral, None, None, frozenset(incidencias))

    resultado_entrada: ResultadoEntrada | None = None
    if laboral:
        resultado_entrada = evaluar_entrada(entrada, horario, zona, reglas)
        if resultado_entrada.retardo:
            incidencias.add(Incidencia.RETARDO)

    salida_comida = por_tipo.get(TipoChecada.SALIDA_COMIDA)
    regreso_comida = por_tipo.get(TipoChecada.REGRESO_COMIDA)
    minutos_comida, incidencia_comida = evaluar_comida(salida_comida, regreso_comida, zona, reglas)
    # Mientras el día sigue, que todavía no coma o no regrese no es incidencia.
    if incidencia_comida is not None and (cerrado or regreso_comida is not None):
        incidencias.add(incidencia_comida)

    if cerrado and TipoChecada.SALIDA not in por_tipo:
        incidencias.add(Incidencia.SALIDA_FALTANTE)

    # D-028: se permite checar en otro puesto, pero queda para revisión.
    if any(c.fuera_de_puesto for c in ordenadas):
        incidencias.add(Incidencia.FUERA_DE_PUESTO)

    return ResultadoDia(
        fecha, situacion, laboral, resultado_entrada, minutos_comida, frozenset(incidencias)
    )
