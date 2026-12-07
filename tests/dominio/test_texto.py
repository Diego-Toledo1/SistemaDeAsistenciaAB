"""Regla "al menos una palabra con letras" (D-098), compartida."""

from __future__ import annotations

import pytest

from asistencia.comun.texto import tiene_palabra


@pytest.mark.parametrize(
    "texto",
    ["hola", "No llegó mi relevo", "mi gafete 123", "Ñoño", "abc", "日本語", "café", "ábc"],
)
def test_con_palabra(texto: str) -> None:
    assert tiene_palabra(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "   ",
        "ab",
        "a b c",
        "12345",
        "①②③",  # números que no son dígitos
        "²³¹",
        "ⅠⅡⅢ",  # números romanos de Unicode
        "١٢٣",  # dígitos arábigos
        "a1b2c3",
        "a_b_c",
        "!!!???",
        "́́́",  # acentos sueltos
        "​​​",
    ],
)
def test_sin_palabra(texto: str) -> None:
    assert not tiene_palabra(texto)
