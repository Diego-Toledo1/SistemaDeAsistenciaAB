from __future__ import annotations

from datetime import date

import pytest

from asistencia.dominio.tiempo import edad_en


@pytest.mark.parametrize(
    ("nacimiento", "fecha", "edad"),
    [
        (date(1970, 12, 2), date(2026, 12, 1), 55),
        (date(1970, 12, 2), date(2026, 12, 2), 56),
        (date(2000, 2, 29), date(2026, 2, 28), 25),
        (date(2000, 2, 29), date(2026, 3, 1), 26),
        (date(2000, 2, 29), date(2028, 2, 29), 28),
        (date(2026, 1, 1), date(2026, 1, 1), 0),
    ],
)
def test_edad(nacimiento: date, fecha: date, edad: int) -> None:
    assert edad_en(nacimiento, fecha) == edad


def test_edad_antes_de_nacer() -> None:
    with pytest.raises(ValueError, match="anterior"):
        edad_en(date(2026, 1, 2), date(2026, 1, 1))
