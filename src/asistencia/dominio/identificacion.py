"""Normalización del nombre escrito por el empleado (P-002).

Una sola función para guardar y para buscar: no importan mayúsculas, acentos,
espacios de más ni el orden de las palabras.
"""

from __future__ import annotations

import unicodedata

LONGITUD_MAXIMA = 200


def normalizar_nombre(nombre: str) -> str:
    """ "Pérez  López, Juan" → "juan lopez perez".

    Se quitan acentos y diéresis (la ñ se conserva como letra propia), se
    descartan signos y las palabras se ordenan alfabéticamente.
    """
    texto = nombre[:LONGITUD_MAXIMA].casefold()
    texto = texto.replace("ñ", "\x00")  # proteger la ñ
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("\x00", "ñ")
    limpio = "".join(c if c.isalnum() or c == "ñ" else " " for c in texto)
    return " ".join(sorted(limpio.split()))
