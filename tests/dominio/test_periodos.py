"""Periodos de los reportes (parte 9a): bordes de semana, mes, año bisiesto y recorte."""

from __future__ import annotations

from datetime import date

import pytest

from asistencia.dominio.periodos import Periodo, TipoPeriodo, parte_cerrada, periodo_de


def test_diario_es_el_mismo_dia() -> None:
    p = periodo_de(TipoPeriodo.DIARIO, date(2026, 12, 9))
    assert (p.desde, p.hasta, p.dias) == (date(2026, 12, 9), date(2026, 12, 9), 1)


@pytest.mark.parametrize(
    "referencia",
    [date(2026, 11, 30), date(2026, 12, 2), date(2026, 12, 6)],  # lunes, miércoles, domingo
)
def test_semana_de_lunes_a_domingo(referencia: date) -> None:
    p = periodo_de(TipoPeriodo.SEMANAL, referencia)
    assert (p.desde, p.hasta) == (date(2026, 11, 30), date(2026, 12, 6))
    assert p.desde.weekday() == 0 and p.dias == 7


def test_semana_que_cruza_el_año() -> None:
    p = periodo_de(TipoPeriodo.SEMANAL, date(2027, 1, 1))
    assert (p.desde, p.hasta) == (date(2026, 12, 28), date(2027, 1, 3))


@pytest.mark.parametrize(
    ("referencia", "ultimo"),
    [
        (date(2026, 12, 31), date(2026, 12, 31)),
        (date(2026, 2, 14), date(2026, 2, 28)),
        (date(2028, 2, 1), date(2028, 2, 29)),  # bisiesto
        (date(2026, 4, 30), date(2026, 4, 30)),
    ],
)
def test_mes_completo(referencia: date, ultimo: date) -> None:
    p = periodo_de(TipoPeriodo.MENSUAL, referencia)
    assert (p.desde, p.hasta) == (referencia.replace(day=1), ultimo)


def test_año_bisiesto_tiene_366_dias() -> None:
    p = periodo_de(TipoPeriodo.ANUAL, date(2028, 7, 4))
    assert (p.desde, p.hasta, p.dias) == (date(2028, 1, 1), date(2028, 12, 31), 366)


def test_parte_cerrada_recorta_al_ultimo_dia_cerrado() -> None:
    p = periodo_de(TipoPeriodo.MENSUAL, date(2026, 12, 9))
    assert parte_cerrada(p, date(2026, 12, 8)) == Periodo(
        TipoPeriodo.MENSUAL, date(2026, 12, 1), date(2026, 12, 8)
    )


def test_parte_cerrada_completa_si_ya_cerro() -> None:
    p = periodo_de(TipoPeriodo.MENSUAL, date(2026, 11, 9))
    assert parte_cerrada(p, date(2026, 12, 8)) == p


def test_parte_cerrada_el_primer_dia() -> None:
    p = periodo_de(TipoPeriodo.MENSUAL, date(2026, 12, 1))
    assert parte_cerrada(p, date(2026, 12, 1)) == Periodo(
        TipoPeriodo.MENSUAL, date(2026, 12, 1), date(2026, 12, 1)
    )


def test_sin_dias_cerrados() -> None:
    p = periodo_de(TipoPeriodo.DIARIO, date(2026, 12, 9))
    assert parte_cerrada(p, date(2026, 12, 8)) is None
