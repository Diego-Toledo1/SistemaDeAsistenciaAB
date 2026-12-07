"""Regla "al menos una palabra con letras" (D-098), compartida."""

from __future__ import annotations

import pytest

from asistencia.comun.texto import limpiar, tiene_palabra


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


@pytest.mark.parametrize(
    ("texto", "limpio"),
    [
        ("  Se le   llamó  ", "Se le llamó"),
        ("llegó\nmi\trelevo", "llegó mi relevo"),  # los saltos separan palabras
        ("Se le\x00 llamó", "Se le llamó"),  # PostgreSQL no guarda el carácter nulo
        ("abc‮def", "abcdef"),  # control bidireccional
        ("abc​﻿", "abc"),  # formato invisible
        ("abc", "abc"),  # uso privado
        ("café ñandú", "café ñandú"),
        ("é", "é"),  # marca combinante: se queda
    ],
)
def test_limpiar(texto: str, limpio: str) -> None:
    assert limpiar(texto) == limpio


@pytest.mark.parametrize(
    "revisar",
    [
        "asistencia.registros.correcciones:revisar_motivo",
        "asistencia.registros.manual:revisar_ubicacion",
        "asistencia.registros.incidencias:revisar_comentario",
        "asistencia.registros.mensajes:revisar_comentario",
    ],
)
def test_todas_las_pantallas_quitan_invisibles(revisar: str) -> None:
    # Antes, un carácter nulo en el motivo o comentario daba error 500 al guardar.
    import importlib

    modulo, funcion = revisar.split(":")
    limpia = getattr(importlib.import_module(modulo), funcion)
    assert limpia("Caseta\x00 norte‮ del acceso") == "Caseta norte del acceso"
