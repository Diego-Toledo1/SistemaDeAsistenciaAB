"""Reglas de texto compartidas por motivos, comentarios, ubicaciones y dudas."""

from __future__ import annotations

import unicodedata

# Lo que PostgreSQL no guarda (el carácter nulo, mitades de pares sustitutos) o
# no se ve y puede alterar cómo se muestra un texto (formato invisible, control
# bidireccional), y los caracteres privados o sin asignar.
_INVISIBLES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})


def limpiar(texto: str) -> str:
    """Sin invisibles ni controles, con los espacios y saltos juntados en uno."""
    # Los saltos de línea y tabuladores son controles, pero separan palabras.
    sin_invisibles = "".join(
        " " if c.isspace() else c
        for c in texto
        if c.isspace() or unicodedata.category(c) not in _INVISIBLES
    )
    return " ".join(sin_invisibles.split())


def tiene_palabra(texto: str, letras: int = 3) -> bool:
    """Hay al menos una palabra de ``letras`` letras seguidas (D-098).

    Solo cuentan las letras (categorías Unicode L*): los números, aunque no
    sean dígitos ("①②③", "²³¹", "ⅠⅡⅢ"), no explican nada. Los acentos
    sueltos (marcas combinantes) no cortan la palabra ni cuentan como letra.
    """
    seguidas = 0
    for c in texto:
        categoria = unicodedata.category(c)
        if categoria.startswith("L"):
            seguidas += 1
            if seguidas >= letras:
                return True
        elif not categoria.startswith("M"):
            seguidas = 0
    return False
