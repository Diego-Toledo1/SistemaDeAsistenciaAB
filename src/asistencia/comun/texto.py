"""Reglas de texto compartidas por motivos, comentarios, ubicaciones y dudas."""

from __future__ import annotations

import unicodedata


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
