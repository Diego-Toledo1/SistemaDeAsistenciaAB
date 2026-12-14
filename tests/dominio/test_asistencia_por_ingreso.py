"""Asistencia por corrección de ingreso (D-157): días agregados sin checadas."""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from asistencia.dominio.evaluacion import (
    AjusteFalta,
    Checada,
    EstadoMomento,
    Horario,
    Incidencia,
    ResultadoDia,
    SituacionDia,
    aplicar_ajuste_falta,
    aplicar_asistencia_por_ingreso,
    estado_momento,
    evaluar_dia,
    porcentaje_asistencia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia
from asistencia.panel import presentacion as p
from tests.dominio.conftest import CDMX

LUNES = date(2026, 11, 23)
DOMINGO = date(2026, 11, 29)
ALTA = date(2026, 1, 1)
CERRADO = datetime(2026, 12, 1, 12, 0, tzinfo=CDMX)
HORARIO = Horario(time(7), 480)


def _dia(
    reglas: ReglasAsistencia,
    checadas: list[Checada] | None = None,
    fecha: date = LUNES,
    ahora: datetime = CERRADO,
    vacaciones: bool = False,
) -> ResultadoDia:
    r = evaluar_dia(fecha, checadas or [], HORARIO, CDMX, reglas, ALTA, None, ahora, vacaciones)
    return aplicar_asistencia_por_ingreso(r)


def _en(h: int, m: int = 0, zona: ZoneInfo = CDMX) -> datetime:
    return datetime.combine(LUNES, time(h, m), tzinfo=zona)


def test_dia_sin_checadas_cuenta_como_asistencia(reglas: ReglasAsistencia) -> None:
    r = _dia(reglas)
    assert r.por_ingreso and r.asistio and r.esperado
    assert not r.incidencias
    assert estado_momento(r) is EstadoMomento.POR_INGRESO
    assert porcentaje_asistencia([r]) == 100.0
    assert p.estado(EstadoMomento.POR_INGRESO)[0] == "Asistencia por corrección de ingreso"
    assert p.sin_marca(r, TipoChecada.ENTRADA) == "Según horario"


def test_con_checadas_se_calcula_con_ellas(reglas: ReglasAsistencia) -> None:
    # Solo la entrada, tarde: no se rellena, se ve como es.
    r = _dia(reglas, [Checada(TipoChecada.ENTRADA, _en(7, 40))])
    assert not r.por_ingreso
    assert Incidencia.RETARDO in r.incidencias and Incidencia.SALIDA_FALTANTE in r.incidencias


def test_descanso_y_vacaciones_no_cambian(reglas: ReglasAsistencia) -> None:
    descanso = _dia(reglas, fecha=DOMINGO)
    assert not descanso.por_ingreso and descanso.situacion is SituacionDia.DESCANSO
    vacaciones = _dia(reglas, vacaciones=True)
    assert not vacaciones.por_ingreso and vacaciones.vacaciones


def test_dia_en_curso_no_se_rellena(reglas: ReglasAsistencia) -> None:
    r = _dia(reglas, ahora=_en(9))
    assert r.situacion is SituacionDia.EN_CURSO and not r.por_ingreso


def test_falta_marcada_despues_vale_la_falta(reglas: ReglasAsistencia) -> None:
    r = aplicar_ajuste_falta(_dia(reglas), AjusteFalta.MARCADA)
    assert not r.asistio and r.incidencias == frozenset({Incidencia.FALTA})
    assert estado_momento(r) is EstadoMomento.FALTA
    assert p.sin_marca(r, TipoChecada.ENTRADA) == "Sin registro"


def test_quitar_falta_no_aplica(reglas: ReglasAsistencia) -> None:
    r = _dia(reglas)
    assert aplicar_ajuste_falta(r, AjusteFalta.QUITADA) == r
