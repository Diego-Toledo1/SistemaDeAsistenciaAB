"""Reglas para corregir una checada desde el panel (parte 5a)."""

from __future__ import annotations

from datetime import UTC, datetime

from asistencia.dominio.correcciones import (
    HAY_POSTERIORES,
    HORA_FUTURA,
    ORDEN_INCORRECTO,
    validar_ajuste,
    validar_anulacion,
)
from asistencia.dominio.evaluacion import Checada
from asistencia.dominio.jornada import TipoChecada as T


def h(hora: int, minuto: int = 0) -> datetime:
    return datetime(2026, 11, 23, hora, minuto, tzinfo=UTC)


AHORA = h(23)
DIA = [
    Checada(T.ENTRADA, h(7)),
    Checada(T.SALIDA_COMIDA, h(12)),
    Checada(T.REGRESO_COMIDA, h(13)),
    Checada(T.SALIDA, h(15)),
]


def test_ajuste_dentro_del_orden() -> None:
    assert validar_ajuste(DIA, T.ENTRADA, h(6, 45), AHORA) is None
    assert validar_ajuste(DIA, T.SALIDA, h(16), AHORA) is None


def test_ajuste_que_rompe_el_orden() -> None:
    assert validar_ajuste(DIA, T.ENTRADA, h(12, 30), AHORA) == ORDEN_INCORRECTO
    assert validar_ajuste(DIA, T.SALIDA, h(13), AHORA) == ORDEN_INCORRECTO  # igual no vale


def test_ajuste_a_una_hora_que_no_llega() -> None:
    assert validar_ajuste(DIA, T.SALIDA, h(23, 1), AHORA) == HORA_FUTURA


def test_ajuste_con_dia_incompleto() -> None:
    assert validar_ajuste(DIA[:1], T.ENTRADA, h(8), AHORA) is None


def test_anular_solo_la_ultima() -> None:
    assert validar_anulacion(DIA, T.SALIDA) is None
    assert validar_anulacion(DIA, T.ENTRADA) == HAY_POSTERIORES
    assert validar_anulacion(DIA[:2], T.SALIDA_COMIDA) is None


def test_dia_desordenado_se_arregla_paso_a_paso() -> None:
    # Dos desórdenes: ningún ajuste solo deja el día en orden, pero cada uno lo mejora.
    dia = [
        Checada(T.ENTRADA, h(7)),
        Checada(T.SALIDA_COMIDA, h(6, 50)),
        Checada(T.REGRESO_COMIDA, h(13)),
        Checada(T.SALIDA, h(12, 30)),
    ]
    assert validar_ajuste(dia, T.SALIDA_COMIDA, h(12), AHORA) is None
    arreglado = [dia[0], Checada(T.SALIDA_COMIDA, h(12)), dia[2], dia[3]]
    assert validar_ajuste(arreglado, T.SALIDA, h(15), AHORA) is None
    # Uno que no mejora nada sigue rechazado.
    assert validar_ajuste(dia, T.ENTRADA, h(7, 30), AHORA) == ORDEN_INCORRECTO


def test_agregado_valido() -> None:
    from asistencia.dominio.correcciones import validar_agregado

    assert validar_agregado([], T.ENTRADA, h(7), AHORA) is None
    assert validar_agregado(DIA[:2], T.REGRESO_COMIDA, h(13), AHORA) is None


def test_agregado_rechazado() -> None:
    from asistencia.dominio.correcciones import FALTAN_PREVIAS, YA_EXISTE, validar_agregado

    assert validar_agregado(DIA, T.ENTRADA, h(6), AHORA) == YA_EXISTE
    assert validar_agregado([], T.SALIDA, h(15), AHORA) == FALTAN_PREVIAS.format(
        "entrada, salida a comer, regreso de comer"
    )
    assert validar_agregado(DIA[:2], T.REGRESO_COMIDA, h(11), AHORA) == ORDEN_INCORRECTO
    assert validar_agregado([], T.ENTRADA, h(23, 30), AHORA) == HORA_FUTURA
