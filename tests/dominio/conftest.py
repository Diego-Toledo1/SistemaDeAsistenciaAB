from __future__ import annotations

from datetime import time
from zoneinfo import ZoneInfo

import pytest

from asistencia.dominio.evaluacion import Horario
from asistencia.dominio.reglas import ReglaComida, ReglasAsistencia

CDMX = ZoneInfo("America/Mexico_City")
CANCUN = ZoneInfo("America/Cancun")
TIJUANA = ZoneInfo("America/Tijuana")


@pytest.fixture
def reglas() -> ReglasAsistencia:
    """Configuración vigente de la especificación v0.3 (datos de prueba)."""
    return ReglasAsistencia(
        tolerancia_entrada_min=15,
        dias_laborales=frozenset(range(6)),  # lunes a sábado
        regla_comida=ReglaComida.REGISTRO_E_INCIDENCIA,
        duracion_comida_min=60,
        tolerancia_comida_min=0,
        minutos_entre_checadas=5,
        dudas_por_dia=3,
    )


@pytest.fixture
def horario_7() -> Horario:
    return Horario(hora_entrada=time(7, 0), duracion_min=480)
