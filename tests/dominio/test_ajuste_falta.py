"""Marcar y quitar falta (parte 7c, P-019, D-121): el ajuste sobre el día calculado."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from asistencia.dominio.evaluacion import (
    AccionFalta,
    AjusteFalta,
    Checada,
    EstadoMomento,
    Horario,
    Incidencia,
    ResultadoDia,
    SituacionDia,
    acciones_falta,
    aplicar_ajuste_falta,
    estado_momento,
    evaluar_dia,
    porcentaje_asistencia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia
from asistencia.panel import presentacion as p
from tests.dominio.conftest import CDMX

E, SC, RC, S = (
    TipoChecada.ENTRADA,
    TipoChecada.SALIDA_COMIDA,
    TipoChecada.REGRESO_COMIDA,
    TipoChecada.SALIDA,
)
LUNES = date(2026, 11, 23)
DOMINGO = date(2026, 11, 29)
ALTA = date(2026, 1, 1)
CERRADO = datetime(2026, 12, 1, 12, 0, tzinfo=CDMX)
HORARIO = Horario(time(7), 480)


def _en(fecha: date, h: int, m: int = 0, zona: ZoneInfo = CDMX) -> datetime:
    return datetime.combine(fecha, time(h, m), tzinfo=zona)


def _dia(
    reglas: ReglasAsistencia,
    checadas: list[Checada],
    fecha: date = LUNES,
    ahora: datetime = CERRADO,
    vacaciones: bool = False,
    baja: date | None = None,
) -> ResultadoDia:
    return evaluar_dia(fecha, checadas, HORARIO, CDMX, reglas, ALTA, baja, ahora, vacaciones)


def _con_retardo_y_comida_larga() -> list[Checada]:
    return [
        Checada(E, _en(LUNES, 7, 40)),
        Checada(SC, _en(LUNES, 12)),
        Checada(RC, _en(LUNES, 13, 30)),
        Checada(S, _en(LUNES, 15)),
    ]


# --- Falta marcada --------------------------------------------------------------


def test_marcada_deja_solo_la_falta(reglas: ReglasAsistencia) -> None:
    """D-121: "sale con falta y ya": sin retardo ni comida, con las checadas a la vista."""
    calculado = _dia(reglas, _con_retardo_y_comida_larga())
    assert {Incidencia.RETARDO, Incidencia.COMIDA_LARGA} <= calculado.incidencias
    r = aplicar_ajuste_falta(calculado, AjusteFalta.MARCADA)
    assert r.incidencias == frozenset({Incidencia.FALTA})
    assert r.entrada is None and r.minutos_comida is None
    assert len(r.checadas) == 4  # no se borran
    assert r.falta is AjusteFalta.MARCADA
    assert not r.asistio and r.esperado
    assert estado_momento(r) is EstadoMomento.FALTA


def test_marcada_quita_tambien_las_anomalias(reglas: ReglasAsistencia) -> None:
    checadas = [Checada(E, _en(LUNES, 7), fuera_de_puesto=True), Checada(S, _en(LUNES, 15))]
    calculado = _dia(reglas, checadas)
    assert Incidencia.FUERA_DE_PUESTO in calculado.incidencias
    r = aplicar_ajuste_falta(calculado, AjusteFalta.MARCADA)
    assert r.incidencias == frozenset({Incidencia.FALTA})


def test_marcada_hoy_cuenta_como_falta_aunque_el_dia_siga(reglas: ReglasAsistencia) -> None:
    ahora = _en(LUNES, 9)
    calculado = _dia(reglas, [Checada(E, _en(LUNES, 7))], ahora=ahora)
    assert calculado.situacion is SituacionDia.EN_CURSO
    r = aplicar_ajuste_falta(calculado, AjusteFalta.MARCADA)
    assert estado_momento(r) is EstadoMomento.FALTA
    assert porcentaje_asistencia([r]) == 0


def test_marcada_cuenta_en_el_porcentaje(reglas: ReglasAsistencia) -> None:
    vino = _dia(reglas, [Checada(E, _en(LUNES, 7)), Checada(S, _en(LUNES, 15))])
    marcada = aplicar_ajuste_falta(vino, AjusteFalta.MARCADA)
    assert porcentaje_asistencia([vino, marcada]) == 50


# --- Falta quitada --------------------------------------------------------------


def test_quitada_deja_de_ser_falta_y_sale_del_porcentaje(reglas: ReglasAsistencia) -> None:
    calculado = _dia(reglas, [])
    assert Incidencia.FALTA in calculado.incidencias
    r = aplicar_ajuste_falta(calculado, AjusteFalta.QUITADA)
    assert Incidencia.FALTA not in r.incidencias
    assert r.falta is AjusteFalta.QUITADA
    assert not r.esperado
    assert estado_momento(r) is EstadoMomento.FALTA_QUITADA
    assert porcentaje_asistencia([r]) is None


def test_quitada_conserva_las_demas_incidencias(reglas: ReglasAsistencia) -> None:
    """Sin entrada pero con salida: la falta se quita; la anomalía se queda."""
    calculado = _dia(reglas, [Checada(S, _en(LUNES, 15))])
    assert Incidencia.SECUENCIA_INCOMPLETA in calculado.incidencias
    r = aplicar_ajuste_falta(calculado, AjusteFalta.QUITADA)
    assert r.incidencias == calculado.incidencias - {Incidencia.FALTA}


def test_quitada_sin_falta_no_cambia_nada(reglas: ReglasAsistencia) -> None:
    """Se quitó la falta y después se registró la entrada: manda lo que hay."""
    calculado = _dia(reglas, [Checada(E, _en(LUNES, 7, 40))])
    r = aplicar_ajuste_falta(calculado, AjusteFalta.QUITADA)
    assert r == calculado
    assert r.falta is None


# --- Días que no admiten ajuste -----------------------------------------------


@pytest.mark.parametrize("ajuste", list(AjusteFalta))
def test_descanso_vacaciones_y_fuera_del_periodo_no_cambian(
    reglas: ReglasAsistencia, ajuste: AjusteFalta
) -> None:
    dias = [
        _dia(reglas, [], fecha=DOMINGO),
        _dia(reglas, [Checada(E, _en(DOMINGO, 7))], fecha=DOMINGO),  # checó en descanso
        _dia(reglas, [], vacaciones=True),
        _dia(reglas, [Checada(E, _en(LUNES, 7))], vacaciones=True),
        _dia(reglas, [], baja=LUNES - timedelta(days=1)),
    ]
    for d in dias:
        assert aplicar_ajuste_falta(d, ajuste) == d


def test_sin_ajuste_no_cambia(reglas: ReglasAsistencia) -> None:
    d = _dia(reglas, [])
    assert aplicar_ajuste_falta(d, None) is d


# --- Acciones posibles ------------------------------------------------------------


def test_acciones_posibles(reglas: ReglasAsistencia) -> None:
    falta = _dia(reglas, [])
    vino = _dia(reglas, [Checada(E, _en(LUNES, 7))])
    hoy = _dia(reglas, [], ahora=_en(LUNES, 6))
    assert acciones_falta(falta, None, False) == (AccionFalta.QUITAR,)
    assert acciones_falta(vino, None, False) == (AccionFalta.MARCAR,)
    assert acciones_falta(hoy, None, False) == (AccionFalta.MARCAR,)  # hoy, antes de su hora
    assert acciones_falta(hoy, None, True) == ()  # todavía no empieza en su puesto
    assert acciones_falta(None, None, False) == ()  # día sin calcular
    for ajuste in AjusteFalta:
        assert acciones_falta(falta, ajuste, False) == (AccionFalta.DESHACER,)
        assert acciones_falta(None, ajuste, False) == (AccionFalta.DESHACER,)
    for d in (
        _dia(reglas, [], fecha=DOMINGO),
        _dia(reglas, [], vacaciones=True),
        _dia(reglas, [], baja=LUNES - timedelta(days=1)),
    ):
        assert acciones_falta(d, None, False) == ()


# --- Textos del panel --------------------------------------------------------------


@pytest.mark.parametrize(
    ("minutos", "texto"),
    [(0, "0 min"), (25, "25 min"), (60, "1 h"), (125, "2 h 5 min"), (-3, "0 min")],
)
def test_duracion_texto(minutos: int, texto: str) -> None:
    assert p.duracion_texto(minutos) == texto


def test_que_dice(reglas: ReglasAsistencia) -> None:
    def dice(r: ResultadoDia, ahora: datetime = CERRADO) -> str:
        return p.que_dice(r, HORARIO, CDMX, ahora)

    assert dice(_dia(reglas, [])) == "Nunca registró su entrada."
    tarde = _dia(reglas, [Checada(E, _en(LUNES, 7, 40)), Checada(S, _en(LUNES, 15))])
    assert dice(tarde) == "Entrada tardía por 40 min. Salió a las 3:00 p.m."
    tolerancia = _dia(reglas, [Checada(E, _en(LUNES, 7, 10))])
    assert dice(tolerancia) == (
        "Llegó 10 min tarde, dentro de la tolerancia. No registró su salida."
    )
    ahora = _en(LUNES, 9, 5)
    assert dice(_dia(reglas, [], ahora=ahora), ahora) == (
        "No ha registrado su entrada: debía llegar a las 7:00 a.m. (hace 2 h 5 min)."
    )
    temprano = _en(LUNES, 6)
    assert dice(_dia(reglas, [], ahora=temprano), temprano) == "Entra a las 7:00 a.m."
    comiendo = _en(LUNES, 12, 30)
    r = _dia(reglas, [Checada(E, _en(LUNES, 7)), Checada(SC, _en(LUNES, 12))], ahora=comiendo)
    assert dice(r, comiendo) == "Llegó a tiempo. En comida desde las 12:00 p.m."
    marcada = aplicar_ajuste_falta(tarde, AjusteFalta.MARCADA)
    assert dice(marcada) == "Falta marcada por un administrador."
    assert p.incidencias_texto(marcada) == ["Falta marcada"]
    quitada = aplicar_ajuste_falta(_dia(reglas, []), AjusteFalta.QUITADA)
    assert dice(quitada) == "Falta quitada por un administrador."
    assert dice(_dia(reglas, [], fecha=DOMINGO)) == "Día de descanso."
    assert dice(_dia(reglas, [], vacaciones=True)) == "De vacaciones."
    assert dice(_dia(reglas, [], baja=LUNES - timedelta(days=1))) == (
        "Fuera de su periodo de trabajo."
    )
    domingo = _dia(reglas, [Checada(E, _en(DOMINGO, 7))], fecha=DOMINGO)
    assert dice(domingo).startswith("Checó en su día de descanso a las 7:00 a.m.")
    assert p.que_dice(None, HORARIO, CDMX, CERRADO) == "No se pudo calcular el día."
    sin_horario = _dia(reglas, [], ahora=ahora)
    assert p.que_dice(sin_horario, None, CDMX, ahora) == "No ha registrado su entrada."
