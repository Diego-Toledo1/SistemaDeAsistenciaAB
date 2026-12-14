"""Evaluación de un día de trabajo: retardo, falta, salida faltante y comida.

Las reglas llegan como ``ReglasAsistencia``; nada está fijo aquí. Supuestos
vigentes (se pueden cambiar cuando el jefe apruebe):

- Solo turnos de día (D-026): la jornada pertenece a la fecha local del puesto.
- Los minutos se cuentan como se ven en el reloj, truncando segundos (D-027).
- El día de la baja todavía cuenta como día del empleado; el siguiente ya no.
- Cada checada se mide en la zona horaria en que se registró (D-046); el día,
  su cierre y la hora de entrada esperada, en la zona del puesto del empleado.
- Datos raros (un hueco en la secuencia, un reloj atrasado) no detienen el
  cálculo: se marcan como anomalía para que un administrador los revise.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from itertools import pairwise
from zoneinfo import ZoneInfo

from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia
from asistencia.dominio.tiempo import a_local, fecha_local, fin_del_dia, truncar_minuto

MINUTOS_POR_DIA = 24 * 60


class HorarioInvalido(ValueError):
    """El horario no es válido (p. ej. cruza la medianoche, D-026)."""


class ChecadaFueraDeDia(ValueError):
    """Se pasó una checada que no pertenece a la fecha evaluada."""


class ChecadaRepetida(ValueError):
    """Se pasaron dos checadas del mismo tipo para el mismo día."""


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
    # Zona en que se registró (D-046); ``None`` = la del puesto del empleado.
    zona: ZoneInfo | None = None
    # La hora vigente viene de una corrección o de un registro manual.
    corregida: bool = False
    # Quedó en lugar de otra del mismo tipo y día (ver ``dominio.correcciones``).
    sustituyo_otra: bool = False


class Incidencia(StrEnum):
    FALTA = "FALTA"
    RETARDO = "RETARDO"
    SALIDA_FALTANTE = "SALIDA_FALTANTE"
    COMIDA_SIN_MARCAR = "COMIDA_SIN_MARCAR"
    COMIDA_SIN_REGRESO = "COMIDA_SIN_REGRESO"
    COMIDA_CORTA = "COMIDA_CORTA"
    COMIDA_LARGA = "COMIDA_LARGA"
    FUERA_DE_PUESTO = "FUERA_DE_PUESTO"
    CHECO_EN_VACACIONES = "CHECO_EN_VACACIONES"  # D-081
    # Anomalías: el día no se puede leer con certeza y requiere revisión.
    SECUENCIA_INCOMPLETA = "SECUENCIA_INCOMPLETA"  # p. ej. salida sin entrada
    HORAS_DESORDENADAS = "HORAS_DESORDENADAS"  # p. ej. el reloj se atrasó
    FUERA_DEL_PERIODO = "FUERA_DEL_PERIODO"  # checada antes del alta o después de la baja
    CHECADA_SUSTITUIDA = "CHECADA_SUSTITUIDA"  # una checada quedó oculta por otra del mismo tipo


class AjusteFalta(StrEnum):
    """Lo que un administrador decidió sobre la falta de un día (P-019, D-116, D-121)."""

    MARCADA = "MARCADA"  # el día es falta y nada más, aunque tenga checadas
    QUITADA = "QUITADA"  # el día ya no cuenta como falta


class SituacionDia(StrEnum):
    NO_APLICA = "NO_APLICA"  # antes del alta o después de la baja
    DESCANSO = "DESCANSO"  # día no laboral sin checadas
    VACACIONES = "VACACIONES"  # vacaciones sin checadas (D-072)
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
    # Hora vigente de cada checada del día (ya con correcciones).
    checadas: tuple[Checada, ...] = ()
    vacaciones: bool = False
    # Ya le tocaba llegar (hora de entrada más tolerancia, o día cerrado) y
    # es un día que debía trabajar: cuenta para el porcentaje de asistencia.
    esperado: bool = False
    # Ajuste de un administrador que sí cambió el día (``None``: lo que dice el sistema).
    falta: AjusteFalta | None = None
    # D-157: día agregado al mover hacia atrás la fecha de ingreso, sin checadas:
    # cuenta como asistencia completa según su horario.
    por_ingreso: bool = False

    def hora(self, tipo: TipoChecada) -> datetime | None:
        return next((c.instante for c in self.checadas if c.tipo is tipo), None)

    @property
    def asistio(self) -> bool:
        if self.falta is AjusteFalta.MARCADA:
            return False
        return self.por_ingreso or self.hora(TipoChecada.ENTRADA) is not None


def _minutos(inicio: datetime, zona_inicio: ZoneInfo, fin: datetime, zona_fin: ZoneInfo) -> int:
    """Minutos de reloj, truncando segundos en la zona de cada hora (D-027)."""
    # A UTC antes de restar: entre dos horas con la misma zona, Python resta
    # la hora de reloj y un cambio de horario daría una hora de más o de menos.
    a = truncar_minuto(a_local(inicio, zona_inicio)).astimezone(UTC)
    b = truncar_minuto(a_local(fin, zona_fin)).astimezone(UTC)
    return int((b - a).total_seconds() // 60)


def entrada_programada(fecha: date, horario: Horario, zona: ZoneInfo) -> datetime:
    return datetime.combine(fecha, horario.hora_entrada, tzinfo=zona)


def evaluar_entrada(
    entrada: datetime, horario: Horario, zona: ZoneInfo, reglas: ReglasAsistencia
) -> ResultadoEntrada:
    """Retardo si la entrada es más de ``tolerancia`` minutos tarde.

    Con tolerancia 15 y entrada a las 07:00: 07:15 a tiempo, 07:16 retardo.
    La hora se lee en ``zona``: la del celular donde se checó.
    """
    programada = entrada_programada(fecha_local(entrada, zona), horario, zona)
    tarde = max(0, _minutos(programada, zona, entrada, zona))
    return ResultadoEntrada(minutos_tarde=tarde, retardo=tarde > reglas.tolerancia_entrada_min)


def evaluar_comida(
    salida_comida: datetime | None,
    regreso_comida: datetime | None,
    zona: ZoneInfo,
    reglas: ReglasAsistencia,
    zona_regreso: ZoneInfo | None = None,
) -> tuple[int | None, Incidencia | None]:
    """Duración de la comida en minutos y la incidencia, si la hay (regla B)."""
    if salida_comida is None:
        return None, Incidencia.COMIDA_SIN_MARCAR
    if regreso_comida is None:
        return None, Incidencia.COMIDA_SIN_REGRESO
    minutos = _minutos(salida_comida, zona, regreso_comida, zona_regreso or zona)
    if minutos < reglas.duracion_comida_min - reglas.tolerancia_comida_min:
        return minutos, Incidencia.COMIDA_CORTA
    if minutos > reglas.duracion_comida_min + reglas.tolerancia_comida_min:
        return minutos, Incidencia.COMIDA_LARGA
    return minutos, None


def _anomalias(ordenadas: Sequence[Checada]) -> set[Incidencia]:
    anomalias: set[Incidencia] = set()
    if any(c.sustituyo_otra for c in ordenadas):
        anomalias.add(Incidencia.CHECADA_SUSTITUIDA)
    # D-028: se permite checar en otro puesto, pero queda para revisión.
    if any(c.fuera_de_puesto for c in ordenadas):
        anomalias.add(Incidencia.FUERA_DE_PUESTO)
    tipos = tuple(c.tipo for c in ordenadas)
    if tipos != SECUENCIA[: len(tipos)]:
        anomalias.add(Incidencia.SECUENCIA_INCOMPLETA)
    if any(b.instante < a.instante for a, b in pairwise(ordenadas)):
        anomalias.add(Incidencia.HORAS_DESORDENADAS)
    return anomalias


def evaluar_dia(
    fecha: date,
    checadas: Sequence[Checada],
    horario: Horario,
    zona: ZoneInfo,
    reglas: ReglasAsistencia,
    fecha_alta: date,
    fecha_baja: date | None,
    ahora: datetime,
    vacaciones: bool = False,
) -> ResultadoDia:
    """Evalúa un día de un empleado.

    ``zona`` es la del puesto del empleado: define el día, su cierre y la
    hora de entrada esperada. Cada checada se lee en su propia zona.
    ``checadas`` son las del día, ya con correcciones aplicadas, a lo más
    una por tipo. Las incidencias que dependen de que el día termine (falta,
    salida faltante, comida sin marcar) solo aparecen cuando ``ahora`` ya
    pasó la medianoche local del día evaluado.
    """
    ordenadas = _validar_y_ordenar(fecha, checadas, zona)

    laboral = reglas.es_dia_laboral(fecha)
    activo = fecha >= fecha_alta and (fecha_baja is None or fecha <= fecha_baja)
    if not activo:
        return fuera_del_periodo(fecha, ordenadas, zona, laboral)

    cerrado = ahora >= fin_del_dia(fecha, zona)
    situacion = SituacionDia.CERRADO if cerrado else SituacionDia.EN_CURSO
    por_tipo = {c.tipo: c for c in ordenadas}
    incidencias = _anomalias(ordenadas)
    return _evaluar_activo(
        fecha,
        ordenadas,
        horario,
        zona,
        reglas,
        ahora,
        vacaciones,
        laboral,
        cerrado,
        situacion,
        por_tipo,
        incidencias,
    )


def _validar_y_ordenar(
    fecha: date, checadas: Sequence[Checada], zona: ZoneInfo
) -> tuple[Checada, ...]:
    vistos: set[TipoChecada] = set()
    for c in checadas:
        if fecha_local(c.instante, c.zona or zona) != fecha:
            raise ChecadaFueraDeDia(
                f"Checada del {fecha_local(c.instante, c.zona or zona)} en el día {fecha}."
            )
        if c.tipo in vistos:
            raise ChecadaRepetida(f"Dos checadas {c.tipo} el {fecha}.")
        vistos.add(c.tipo)
    # Por el orden de la jornada, no por la hora: así un reloj atrasado se
    # detecta como anomalía en vez de reordenar la jornada.
    return tuple(sorted(checadas, key=lambda c: SECUENCIA.index(c.tipo)))


def fuera_del_periodo(
    fecha: date, checadas: Sequence[Checada], zona: ZoneInfo, laboral: bool = False
) -> ResultadoDia:
    """Día antes del alta o después de la baja: ni falta ni retardo.

    No necesita horario ni reglas. Si hubo checadas, se marcan para revisión.
    """
    ordenadas = _validar_y_ordenar(fecha, checadas, zona)
    incidencias = _anomalias(ordenadas)
    if ordenadas:
        incidencias.add(Incidencia.FUERA_DEL_PERIODO)
    return ResultadoDia(
        fecha, SituacionDia.NO_APLICA, laboral, None, None, frozenset(incidencias), ordenadas
    )


def _evaluar_activo(
    fecha: date,
    ordenadas: tuple[Checada, ...],
    horario: Horario,
    zona: ZoneInfo,
    reglas: ReglasAsistencia,
    ahora: datetime,
    vacaciones: bool,
    laboral: bool,
    cerrado: bool,
    situacion: SituacionDia,
    por_tipo: dict[TipoChecada, Checada],
    incidencias: set[Incidencia],
) -> ResultadoDia:
    if vacaciones:
        # D-072 y D-081: no hay falta ni retardo; si checó, queda para revisión.
        if not ordenadas:
            return ResultadoDia(
                fecha, SituacionDia.VACACIONES, laboral, None, None, frozenset(), vacaciones=True
            )
        incidencias.add(Incidencia.CHECO_EN_VACACIONES)
        return ResultadoDia(
            fecha, situacion, laboral, None, None, frozenset(incidencias), ordenadas, True
        )

    limite = entrada_programada(fecha, horario, zona) + timedelta(
        minutes=reglas.tolerancia_entrada_min
    )
    # Como el retardo, por minuto de reloj: a las 07:15:30 aún está a tiempo.
    esperado = laboral and (cerrado or truncar_minuto(a_local(ahora, zona)) > limite)
    entrada = por_tipo.get(TipoChecada.ENTRADA)
    if entrada is None:
        if not laboral and not ordenadas:
            return ResultadoDia(fecha, SituacionDia.DESCANSO, laboral, None, None, frozenset())
        if laboral and cerrado:
            incidencias.add(Incidencia.FALTA)
    resultado_entrada: ResultadoEntrada | None = None
    if laboral and entrada is not None:
        resultado_entrada = evaluar_entrada(entrada.instante, horario, entrada.zona or zona, reglas)
        if resultado_entrada.retardo:
            incidencias.add(Incidencia.RETARDO)

    minutos_comida: int | None = None
    if entrada is not None:
        salida_comida = por_tipo.get(TipoChecada.SALIDA_COMIDA)
        regreso_comida = por_tipo.get(TipoChecada.REGRESO_COMIDA)
        minutos_comida, incidencia_comida = evaluar_comida(
            salida_comida.instante if salida_comida else None,
            regreso_comida.instante if regreso_comida else None,
            (salida_comida.zona if salida_comida else None) or zona,
            reglas,
            (regreso_comida.zona if regreso_comida else None) or zona,
        )
        if minutos_comida is not None and minutos_comida < 0:
            # Regreso antes de la salida: ya es HORAS_DESORDENADAS; no hay duración.
            minutos_comida, incidencia_comida = None, None
        # Mientras el día sigue, que todavía no coma o no regrese no es incidencia.
        if incidencia_comida is not None and (cerrado or regreso_comida is not None):
            incidencias.add(incidencia_comida)
        if cerrado and TipoChecada.SALIDA not in por_tipo:
            incidencias.add(Incidencia.SALIDA_FALTANTE)

    return ResultadoDia(
        fecha,
        situacion,
        laboral,
        resultado_entrada,
        minutos_comida,
        frozenset(incidencias),
        ordenadas,
        esperado=esperado,
    )


def admite_ajuste_falta(r: ResultadoDia) -> bool:
    """Día de trabajo de la persona: laboral, dentro de su periodo y sin vacaciones."""
    return (
        r.situacion in (SituacionDia.EN_CURSO, SituacionDia.CERRADO)
        and r.dia_laboral
        and not r.vacaciones
    )


def aplicar_asistencia_por_ingreso(r: ResultadoDia) -> ResultadoDia:
    """Día agregado por una corrección de la fecha de ingreso hacia atrás (D-157).

    Si debía trabajarlo, ya terminó y no tiene ninguna checada, cuenta como
    asistencia completa según su horario: sin falta ni otras incidencias. No se
    inventan checadas; el día queda marcado (``por_ingreso``) para decir de dónde
    sale. Con alguna checada, se calcula con ellas como cualquier día.
    """
    if r.situacion is not SituacionDia.CERRADO or not r.dia_laboral or r.vacaciones or r.checadas:
        return r
    return replace(r, incidencias=frozenset(), esperado=True, por_ingreso=True)


def aplicar_ajuste_falta(r: ResultadoDia, ajuste: AjusteFalta | None) -> ResultadoDia:
    """Aplica la decisión del administrador sobre el resultado que calculó el sistema.

    - Falta marcada: el día queda solo como falta (D-121): sin retardo, comida ni
      otras incidencias; las checadas se conservan para verlas.
    - Falta quitada: si el sistema la calculó, el día deja de ser falta y sale del
      porcentaje de asistencia; las demás incidencias se quedan.

    Si el día ya no admite el ajuste (después se registraron vacaciones, se movió
    la baja, el día dejó de ser falta), se queda como lo calcula el sistema.
    """
    if ajuste is None or not admite_ajuste_falta(r):
        return r
    if ajuste is AjusteFalta.MARCADA:
        return replace(
            r,
            entrada=None,
            minutos_comida=None,
            incidencias=frozenset({Incidencia.FALTA}),
            esperado=True,
            falta=AjusteFalta.MARCADA,
        )
    if Incidencia.FALTA not in r.incidencias:
        return r
    return replace(
        r,
        incidencias=r.incidencias - {Incidencia.FALTA},
        esperado=False,
        falta=AjusteFalta.QUITADA,
    )


class AccionFalta(StrEnum):
    """Lo que el panel ofrece hacer con la falta de un día (P-019)."""

    MARCAR = "marcar"
    QUITAR = "quitar"
    DESHACER = "deshacer"


def acciones_falta(
    r: ResultadoDia | None, vigente: AjusteFalta | None, futuro: bool
) -> tuple[AccionFalta, ...]:
    """Qué se puede hacer con la falta del día.

    ``vigente`` es el último ajuste guardado, aunque ya no cambie el día (por
    ejemplo, una falta quitada a quien después se le registró la entrada): solo
    se deshace. Sin ajuste, se quita la falta que calculó el sistema o se marca
    en un día de trabajo que no es falta, hoy o antes (``futuro``: todavía no
    empieza en su puesto).
    """
    if vigente is not None:
        return (AccionFalta.DESHACER,)
    if r is None or futuro or not admite_ajuste_falta(r):
        return ()
    if Incidencia.FALTA in r.incidencias:
        return (AccionFalta.QUITAR,)
    return (AccionFalta.MARCAR,)


class EstadoMomento(StrEnum):
    """Lo que el panel muestra de cada persona en un día (D-061, diseño aprobado)."""

    NO_APLICA = "NO_APLICA"
    DESCANSO = "DESCANSO"
    VACACIONES = "VACACIONES"
    POR_LLEGAR = "POR_LLEGAR"
    SIN_ENTRADA = "SIN_ENTRADA"
    PRESENTE = "PRESENTE"
    EN_COMIDA = "EN_COMIDA"
    TERMINO = "TERMINO"
    FALTA = "FALTA"
    FALTA_QUITADA = "FALTA_QUITADA"  # P-019: un administrador quitó la falta
    SALIDA_FALTANTE = "SALIDA_FALTANTE"
    POR_INGRESO = "POR_INGRESO"  # D-157: asistencia por corrección de ingreso


def estado_momento(r: ResultadoDia) -> EstadoMomento:
    """Un solo estado, excluyente, para listas y conteos del panel."""
    # Las anomalías no cambian el estado: se ven en las incidencias.
    if r.situacion is SituacionDia.NO_APLICA:
        return EstadoMomento.NO_APLICA
    if r.vacaciones:  # D-072: nunca falta, aunque haya checado
        return EstadoMomento.VACACIONES
    if r.situacion is SituacionDia.DESCANSO:
        return EstadoMomento.DESCANSO
    if r.falta is AjusteFalta.MARCADA:
        return EstadoMomento.FALTA
    if r.falta is AjusteFalta.QUITADA:
        return EstadoMomento.FALTA_QUITADA
    if r.por_ingreso:
        return EstadoMomento.POR_INGRESO
    cerrado = r.situacion is SituacionDia.CERRADO
    if not r.asistio:  # sin entrada, aunque haya otras checadas
        if cerrado:
            return EstadoMomento.FALTA if r.dia_laboral else EstadoMomento.DESCANSO
        return EstadoMomento.SIN_ENTRADA if r.esperado else EstadoMomento.POR_LLEGAR
    if r.hora(TipoChecada.SALIDA) is not None:
        return EstadoMomento.TERMINO
    if cerrado:
        return EstadoMomento.SALIDA_FALTANTE
    en_comida = (
        r.hora(TipoChecada.SALIDA_COMIDA) is not None and r.hora(TipoChecada.REGRESO_COMIDA) is None
    )
    return EstadoMomento.EN_COMIDA if en_comida else EstadoMomento.PRESENTE


def porcentaje_asistencia(resultados: Iterable[ResultadoDia]) -> float | None:
    """Quienes llegaron entre quienes ya debían haber llegado (D-061, diseño).

    No cuentan descansos, vacaciones ni quien todavía está dentro de su
    tolerancia. ``None`` si nadie debía llegar todavía.
    """
    esperados = [r for r in resultados if r.esperado]
    if not esperados:
        return None
    return round(100 * sum(r.asistio for r in esperados) / len(esperados), 1)
