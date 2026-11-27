"""Estados de la jornada y el botón que le toca al empleado.

D-025: un solo botón por estado, en este orden fijo:
ENTRADA → SALIR A COMER → REGRESAR DE COMER → SALIDA.
La salida solo se puede marcar después de regresar de comer.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum
from typing import Final


class TipoChecada(StrEnum):
    ENTRADA = "ENTRADA"
    SALIDA_COMIDA = "SALIDA_COMIDA"
    REGRESO_COMIDA = "REGRESO_COMIDA"
    SALIDA = "SALIDA"


class EstadoJornada(StrEnum):
    SIN_ENTRADA = "SIN_ENTRADA"
    TRABAJANDO = "TRABAJANDO"
    EN_COMIDA = "EN_COMIDA"
    JORNADA_TERMINADA = "JORNADA_TERMINADA"


SECUENCIA: Final[tuple[TipoChecada, ...]] = (
    TipoChecada.ENTRADA,
    TipoChecada.SALIDA_COMIDA,
    TipoChecada.REGRESO_COMIDA,
    TipoChecada.SALIDA,
)

_ESTADO_TRAS: Final[dict[int, EstadoJornada]] = {
    0: EstadoJornada.SIN_ENTRADA,
    1: EstadoJornada.TRABAJANDO,
    2: EstadoJornada.EN_COMIDA,
    3: EstadoJornada.TRABAJANDO,
    4: EstadoJornada.JORNADA_TERMINADA,
}


class SecuenciaInvalida(ValueError):
    """Las checadas del día no siguen el orden permitido."""


class ChecadaNoPermitida(ValueError):
    """La checada pedida no es la que toca en este momento."""


def _validar(tipos: Sequence[TipoChecada]) -> int:
    n = len(tipos)
    if n > len(SECUENCIA) or tuple(tipos) != SECUENCIA[:n]:
        raise SecuenciaInvalida(f"Secuencia de checadas inválida: {[str(t) for t in tipos]}")
    return n


def estado_jornada(tipos_del_dia: Sequence[TipoChecada]) -> EstadoJornada:
    """Estado del empleado según las checadas del día, en orden cronológico."""
    return _ESTADO_TRAS[_validar(tipos_del_dia)]


def siguiente_checada(tipos_del_dia: Sequence[TipoChecada]) -> TipoChecada | None:
    """El único botón que se le muestra; ``None`` si la jornada ya terminó."""
    n = _validar(tipos_del_dia)
    return SECUENCIA[n] if n < len(SECUENCIA) else None


def validar_checada(tipos_del_dia: Sequence[TipoChecada], nueva: TipoChecada) -> None:
    """El servidor rechaza cualquier checada que no sea la que toca."""
    esperada = siguiente_checada(tipos_del_dia)
    if nueva != esperada:
        raise ChecadaNoPermitida(f"Se esperaba {esperada}, llegó {nueva}.")
