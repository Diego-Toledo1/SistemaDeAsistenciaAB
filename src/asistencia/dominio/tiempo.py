"""Utilidades de fecha y hora en la zona horaria del puesto.

Todo instante que entra al dominio debe traer zona horaria (``aware``). Los
cálculos de día, retardo y comida se hacen en la hora local del puesto.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


class InstanteSinZona(ValueError):
    """Se recibió una fecha y hora sin zona horaria."""


def _exigir_zona(instante: datetime) -> None:
    if instante.tzinfo is None or instante.utcoffset() is None:
        raise InstanteSinZona("El instante debe traer zona horaria.")


def a_local(instante: datetime, zona: ZoneInfo) -> datetime:
    _exigir_zona(instante)
    return instante.astimezone(zona)


def fecha_local(instante: datetime, zona: ZoneInfo) -> date:
    return a_local(instante, zona).date()


def truncar_minuto(instante: datetime) -> datetime:
    """La hora como se ve en el reloj, HH:MM (D-027)."""
    return instante.replace(second=0, microsecond=0)


def inicio_del_dia(fecha: date, zona: ZoneInfo) -> datetime:
    return datetime.combine(fecha, time.min, tzinfo=zona)


def fin_del_dia(fecha: date, zona: ZoneInfo) -> datetime:
    """Inicio del día siguiente (exclusivo), en la zona del puesto."""
    return inicio_del_dia(fecha + timedelta(days=1), zona)


def minutos_entre(inicio: datetime, fin: datetime, zona: ZoneInfo) -> int:
    """Minutos de reloj entre dos instantes, truncando segundos (D-027).

    Se trunca cada hora al minuto en la zona del puesto y se resta en UTC
    para que un cambio de horario no altere el resultado.
    """
    a = truncar_minuto(a_local(inicio, zona)).astimezone(UTC)
    b = truncar_minuto(a_local(fin, zona)).astimezone(UTC)
    return int((b - a).total_seconds() // 60)


def edad_en(nacimiento: date, fecha: date) -> int:
    """Años cumplidos. Quien nació un 29 de febrero cumple el 1 de marzo en año no bisiesto."""
    if fecha < nacimiento:
        raise ValueError("La fecha es anterior al nacimiento.")
    antes_del_cumple = (fecha.month, fecha.day) < (nacimiento.month, nacimiento.day)
    return fecha.year - nacimiento.year - antes_del_cumple
