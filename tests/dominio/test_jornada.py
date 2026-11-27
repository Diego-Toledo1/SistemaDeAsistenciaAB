from __future__ import annotations

import pytest

from asistencia.dominio.jornada import (
    ChecadaNoPermitida,
    EstadoJornada,
    SecuenciaInvalida,
    TipoChecada,
    estado_jornada,
    siguiente_checada,
    validar_checada,
)

E, SC, RC, S = (
    TipoChecada.ENTRADA,
    TipoChecada.SALIDA_COMIDA,
    TipoChecada.REGRESO_COMIDA,
    TipoChecada.SALIDA,
)


@pytest.mark.parametrize(
    ("tipos", "estado", "boton"),
    [
        ([], EstadoJornada.SIN_ENTRADA, E),
        ([E], EstadoJornada.TRABAJANDO, SC),
        ([E, SC], EstadoJornada.EN_COMIDA, RC),
        ([E, SC, RC], EstadoJornada.TRABAJANDO, S),
        ([E, SC, RC, S], EstadoJornada.JORNADA_TERMINADA, None),
    ],
)
def test_un_solo_boton_por_estado(
    tipos: list[TipoChecada], estado: EstadoJornada, boton: TipoChecada | None
) -> None:
    assert estado_jornada(tipos) == estado
    assert siguiente_checada(tipos) == boton


def test_trabajando_sin_comida_no_permite_salida() -> None:
    """D-025: la salida va después de regresar de comer."""
    with pytest.raises(ChecadaNoPermitida):
        validar_checada([E], S)


def test_doble_entrada_se_rechaza() -> None:
    with pytest.raises(ChecadaNoPermitida):
        validar_checada([E], E)


def test_jornada_terminada_no_acepta_mas() -> None:
    with pytest.raises(ChecadaNoPermitida):
        validar_checada([E, SC, RC, S], E)


def test_checada_que_toca_se_acepta() -> None:
    validar_checada([E, SC], RC)


@pytest.mark.parametrize(
    "tipos",
    [[SC], [E, RC], [E, SC, S], [E, E], [E, SC, RC, S, E]],
)
def test_secuencias_invalidas(tipos: list[TipoChecada]) -> None:
    with pytest.raises(SecuenciaInvalida):
        estado_jornada(tipos)
