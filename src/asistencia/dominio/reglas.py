"""Reglas de asistencia configurables.

Los valores vienen de la configuración guardada en la base de datos
(``configuracion.ConfiguracionReglas``). ``VALORES_INICIALES`` solo se usa
para sembrar la primera versión de esa configuración; el dominio nunca asume
un valor por su cuenta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Final

# Lunes = 0 ... domingo = 6 (igual que ``date.weekday()``).
LUNES, MARTES, MIERCOLES, JUEVES, VIERNES, SABADO, DOMINGO = range(7)

MAX_TOLERANCIA_MIN: Final = 120
MAX_DURACION_COMIDA_MIN: Final = 240
MAX_ENTRE_CHECADAS_MIN: Final = 60
MAX_DUDAS_POR_DIA: Final = 20


class ReglaComida(StrEnum):
    """Forma de tratar la hora de comida.

    Solo existe la regla B (D-020): el empleado marca salida y regreso de
    comida; si la duración no es la esperada, o no la marcó, es incidencia.
    Las alternativas A (bloqueo) y C (descuento automático) de la
    especificación no están implementadas.
    """

    REGISTRO_E_INCIDENCIA = "B"


class ReglasInvalidas(ValueError):
    """La configuración de reglas no es coherente."""


@dataclass(frozen=True, slots=True)
class ReglasAsistencia:
    tolerancia_entrada_min: int
    dias_laborales: frozenset[int]
    regla_comida: ReglaComida
    duracion_comida_min: int
    tolerancia_comida_min: int
    # Tiempo mínimo entre dos checadas de la misma persona (D-044).
    minutos_entre_checadas: int
    # Dudas que una persona puede enviar al día desde el celular (D-101); 0: ninguna.
    dudas_por_dia: int
    festivos: frozenset[date] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not 0 <= self.tolerancia_entrada_min <= MAX_TOLERANCIA_MIN:
            raise ReglasInvalidas("La tolerancia de entrada está fuera de rango.")
        if not self.dias_laborales:
            raise ReglasInvalidas("Debe haber al menos un día laboral.")
        if not self.dias_laborales <= frozenset(range(7)):
            raise ReglasInvalidas("Los días laborales van de 0 (lunes) a 6 (domingo).")
        if not 1 <= self.duracion_comida_min <= MAX_DURACION_COMIDA_MIN:
            raise ReglasInvalidas("La duración de la comida está fuera de rango.")
        if not 0 <= self.tolerancia_comida_min < self.duracion_comida_min:
            raise ReglasInvalidas("La tolerancia de comida está fuera de rango.")
        if not 0 <= self.minutos_entre_checadas <= MAX_ENTRE_CHECADAS_MIN:
            raise ReglasInvalidas("El tiempo entre checadas está fuera de rango.")
        if not 0 <= self.dudas_por_dia <= MAX_DUDAS_POR_DIA:
            raise ReglasInvalidas("Las dudas por día están fuera de rango.")

    def es_dia_laboral(self, fecha: date) -> bool:
        return fecha.weekday() in self.dias_laborales and fecha not in self.festivos


# Especificación v0.3 (D-012, D-020, D-021, D-022). Solo para sembrar la
# configuración inicial; se cambia desde la base de datos.
VALORES_INICIALES: Final = {
    "tolerancia_entrada_min": 15,
    "dias_laborales": [LUNES, MARTES, MIERCOLES, JUEVES, VIERNES, SABADO],
    "regla_comida": ReglaComida.REGISTRO_E_INCIDENCIA.value,
    "duracion_comida_min": 60,
    "tolerancia_comida_min": 0,
    "festivos": [],
}
