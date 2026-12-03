"""Presentación del panel (parte 4): textos, horas y geometría, sin base de datos."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from asistencia.dominio.evaluacion import (
    Checada,
    EstadoMomento,
    Horario,
    Incidencia,
    ResultadoDia,
    SituacionDia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.panel import presentacion as p

CENTRO = ZoneInfo("America/Mexico_City")
CANCUN = ZoneInfo("America/Cancun")
DIA = date(2026, 11, 23)
HORARIO = Horario(time(7), 480)


def _en(h: int, m: int = 0, zona: ZoneInfo = CENTRO) -> datetime:
    return datetime.combine(DIA, time(h, m), tzinfo=zona)


def _r(
    marcas: dict[TipoChecada, datetime],
    situacion: SituacionDia = SituacionDia.CERRADO,
    **kw: object,
) -> ResultadoDia:
    checadas = tuple(Checada(t, i) for t, i in marcas.items())
    datos: dict[str, object] = {
        "fecha": DIA,
        "situacion": situacion,
        "dia_laboral": True,
        "entrada": None,
        "minutos_comida": None,
        "incidencias": frozenset(),
        "checadas": checadas,
    }
    datos.update(kw)
    return ResultadoDia(**datos)  # type: ignore[arg-type]


def test_todo_estado_e_incidencia_tiene_texto() -> None:
    assert set(p.INCIDENCIAS) == set(Incidencia)
    assert set(p.ESTADOS) == {*EstadoMomento, p.ERROR}
    assert set(p.ORDEN_HOY) <= set(p.ESTADOS)


@pytest.mark.parametrize(
    ("h", "m", "texto"),
    [
        (0, 0, "12:00 a.m."),
        (0, 5, "12:05 a.m."),
        (7, 9, "7:09 a.m."),
        (11, 59, "11:59 a.m."),
        (12, 0, "12:00 p.m."),
        (13, 30, "1:30 p.m."),
        (23, 59, "11:59 p.m."),
    ],
)
def test_hora_12(h: int, m: int, texto: str) -> None:
    assert p.hora_12(time(h, m)) == texto


def test_horario_texto_y_fechas() -> None:
    assert p.horario_texto(HORARIO) == "7:00 a.m. a 3:00 p.m."
    assert p.horario_texto(Horario(time(14), 480)) == "2:00 p.m. a 10:00 p.m."
    assert p.fecha_larga(date(2026, 12, 2)) == "Miércoles 2 de diciembre"
    assert p.fecha_corta(date(2026, 12, 2)) == "2 dic"
    assert p.mes_texto(2026, 11) == "Noviembre de 2026"
    assert p.telefono_texto("5512345678") == "551 234 5678"
    assert p.telefono_texto("") == ""


def test_cada_hora_en_la_zona_en_que_se_registro() -> None:
    r = ResultadoDia(
        DIA,
        SituacionDia.CERRADO,
        True,
        None,
        None,
        frozenset(),
        (Checada(TipoChecada.ENTRADA, _en(7, zona=CANCUN), zona=CANCUN, corregida=True),),
    )
    m = p.marcas(r, CENTRO)
    assert m[TipoChecada.ENTRADA] == p.Marca("7:00 a.m.", True)
    assert p.jornada_texto(r, CENTRO) == "Entrada 7:00 a.m. (corregida)"


@pytest.mark.parametrize(
    ("situacion", "kw", "texto"),
    [
        (SituacionDia.EN_CURSO, {}, "Aún no"),
        (SituacionDia.CERRADO, {}, "Sin registro"),
        (SituacionDia.DESCANSO, {}, "Descanso"),
        (SituacionDia.VACACIONES, {"vacaciones": True}, "Vacaciones"),
    ],
)
def test_texto_de_hora_faltante(situacion: SituacionDia, kw: dict[str, object], texto: str) -> None:
    assert p.sin_marca(_r({}, situacion, **kw)) == texto
    assert p.sin_marca(None) == "Sin calcular"


def test_jornada_completa() -> None:
    r = _r(
        {
            TipoChecada.ENTRADA: _en(7),
            TipoChecada.SALIDA_COMIDA: _en(12),
            TipoChecada.REGRESO_COMIDA: _en(13),
            TipoChecada.SALIDA: _en(15),
        }
    )
    tramos = p.jornada(r, CENTRO, HORARIO, _en(18))
    assert [t.color for t in tramos] == ["presente", "comida", "presente"]
    # 4 a.m. a 11 p.m. = 1140 minutos; 7 a.m. está a 180.
    assert tramos[0].x == pytest.approx(180 / 1140 * 100, abs=0.01)
    assert tramos[2].x + tramos[2].ancho == pytest.approx(660 / 1140 * 100, abs=0.01)


def test_jornada_en_curso_llega_hasta_ahora() -> None:
    r = _r({TipoChecada.ENTRADA: _en(7), TipoChecada.SALIDA_COMIDA: _en(12)}, SituacionDia.EN_CURSO)
    tramos = p.jornada(r, CENTRO, HORARIO, _en(12, 30).astimezone(UTC))
    assert [t.color for t in tramos] == ["presente", "comida"]
    assert tramos[1].ancho == pytest.approx(30 / 1140 * 100, abs=0.01)


def test_sin_entrada_muestra_el_horario_esperado() -> None:
    plan = p.jornada(_r({}), CENTRO, HORARIO, _en(18))
    assert [t.color for t in plan] == ["plan"]
    assert p.jornada(_r({}), CENTRO, None, _en(18)) == []
    assert p.jornada(_r({}, dia_laboral=False), CENTRO, HORARIO, _en(18)) == []
    assert p.jornada(_r({}, vacaciones=True), CENTRO, HORARIO, _en(18)) == []
    assert p.jornada(None, CENTRO, HORARIO, _en(18)) == []


def test_horas_desordenadas_no_dibujan_tramos_negativos() -> None:
    r = _r(
        {
            TipoChecada.ENTRADA: _en(9),
            TipoChecada.SALIDA_COMIDA: _en(8),
            TipoChecada.REGRESO_COMIDA: _en(7),
        }
    )
    for t in p.jornada(r, CENTRO, HORARIO, _en(18)):
        assert t.ancho > 0 and 0 <= t.x <= 100 and t.x + t.ancho <= 100.01


def test_fuera_de_la_barra_se_recorta() -> None:
    r = _r({TipoChecada.ENTRADA: _en(2), TipoChecada.SALIDA: _en(23, 50)})
    (t,) = p.jornada(r, CENTRO, HORARIO, _en(23, 55))
    assert t.x == 0 and t.ancho == 100


def test_barras() -> None:
    b = p.barras([("A", 50.0, "presente", None), ("B", None, "presente", "/x")], maximo=100)
    assert (b[0].texto, b[0].ancho) == ("50%", 50)
    assert (b[1].texto, b[1].ancho, b[1].href) == ("Sin datos", 0, "/x")
    c = p.barras([("A", 4, "sin", None), ("B", 2, "sin", None), ("C", 0, "sin", None)])
    assert [x.ancho for x in c] == [100, 50, 0]
    assert [x.texto for x in c] == ["4", "2", "0"]
    assert p.barras([]) == []


def test_columnas() -> None:
    cols = p.columnas([(DIA, 0, "/a"), (date(2026, 11, 24), 4, "/b")], "faltas")
    assert [c.alto for c in cols] == [0, 84]
    assert [c.y for c in cols] == [100, 16]
    assert cols[1].texto == "Martes 24 de noviembre: 4 faltas"
    assert cols[0].x + cols[0].ancho < cols[1].x
    assert p.columnas([], "faltas") == []
    assert p.columnas([(DIA, 0, "/a")], "faltas")[0].alto == 0


def test_entrada_tarde_no_dice_aun_no() -> None:
    r = _r({}, SituacionDia.EN_CURSO, esperado=True)
    assert p.sin_marca(r, TipoChecada.ENTRADA) == "Sin registro"
    assert p.sin_marca(r, TipoChecada.SALIDA) == "Aún no"
    temprano = _r({}, SituacionDia.EN_CURSO, esperado=False)
    assert p.sin_marca(temprano, TipoChecada.ENTRADA) == "Aún no"


def test_porcentaje_texto() -> None:
    assert p.porcentaje_texto(None) == "Nadie debía llegar todavía"
    assert p.porcentaje_texto(0.0) == "0%"
    assert p.porcentaje_texto(66.7) == "66.7%"
