"""Periodos de los reportes (parte 9, D-068): diario, semanal, mensual y anual.

Solo fechas: qué días cubre un periodo y qué parte de él ya cerró. La semana
va de lunes a domingo.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class TipoPeriodo(StrEnum):
    DIARIO = "DIARIO"
    SEMANAL = "SEMANAL"
    MENSUAL = "MENSUAL"
    ANUAL = "ANUAL"


@dataclass(frozen=True, slots=True)
class Periodo:
    tipo: TipoPeriodo
    desde: date
    hasta: date

    @property
    def dias(self) -> int:
        return (self.hasta - self.desde).days + 1


def periodo_de(tipo: TipoPeriodo, referencia: date) -> Periodo:
    """El periodo de ``tipo`` que contiene ``referencia``."""
    if tipo is TipoPeriodo.DIARIO:
        return Periodo(tipo, referencia, referencia)
    if tipo is TipoPeriodo.SEMANAL:
        lunes = referencia - timedelta(days=referencia.weekday())
        return Periodo(tipo, lunes, lunes + timedelta(days=6))
    if tipo is TipoPeriodo.MENSUAL:
        primero = referencia.replace(day=1)
        siguiente = date(primero.year + primero.month // 12, primero.month % 12 + 1, 1)
        return Periodo(tipo, primero, siguiente - timedelta(days=1))
    return Periodo(tipo, date(referencia.year, 1, 1), date(referencia.year, 12, 31))


def parte_cerrada(periodo: Periodo, ultimo_cerrado: date) -> Periodo | None:
    """Los días del periodo que ya cerraron; ``None`` si todavía no cierra ninguno.

    Un reporte solo lleva días cerrados: un día en curso cambiaría después de
    exportarlo.
    """
    if ultimo_cerrado < periodo.desde:
        return None
    return Periodo(periodo.tipo, periodo.desde, min(periodo.hasta, ultimo_cerrado))
