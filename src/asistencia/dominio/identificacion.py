"""Identificación del empleado por el nombre que escribe (P-002).

Una sola función de normalización para guardar y para buscar: no importan
mayúsculas, acentos, espacios de más ni el orden de las palabras. La
resolución de homónimos sigue D-029 (provisional).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from enum import StrEnum

LONGITUD_MAXIMA = 200


def normalizar_nombre(nombre: str) -> str:
    """ "Pérez  López, Juan" → "juan lopez perez".

    Se quitan acentos y diéresis (la ñ se conserva como letra propia), se
    descartan signos y las palabras se ordenan alfabéticamente.
    """
    # NFC primero: la ñ puede llegar como "n" más una tilde aparte.
    texto = unicodedata.normalize("NFC", nombre[:LONGITUD_MAXIMA]).casefold()
    texto = texto.replace("ñ", "\x00")  # proteger la ñ
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("\x00", "ñ")
    limpio = "".join(c if c.isalnum() or c == "ñ" else " " for c in texto)
    return " ".join(sorted(limpio.split()))


class ResultadoIdentificacion(StrEnum):
    ENCONTRADO = "ENCONTRADO"
    NO_ENCONTRADO = "NO_ENCONTRADO"
    # Dos o más empleados con el mismo nombre que el puesto no distingue.
    HOMONIMO = "HOMONIMO"


@dataclass(frozen=True, slots=True)
class Candidato:
    """Empleado activo cuyo nombre normalizado coincide con el escrito."""

    empleado_id: Hashable
    puesto_id: Hashable


@dataclass(frozen=True, slots=True)
class Identificacion:
    resultado: ResultadoIdentificacion
    empleado_id: Hashable | None = None


def resolver_empleado(candidatos: Sequence[Candidato], puesto_celular: Hashable) -> Identificacion:
    """Decide a quién corresponde el nombre escrito (D-029).

    - Ningún candidato: no encontrado.
    - Uno solo: ese, aunque sea de otro puesto (D-028).
    - Varios: se desempata con el puesto del celular; si ahí no queda
      exactamente uno, es homónimo y no se registra nada.
    """
    if not candidatos:
        return Identificacion(ResultadoIdentificacion.NO_ENCONTRADO)
    if len(candidatos) == 1:
        return Identificacion(ResultadoIdentificacion.ENCONTRADO, candidatos[0].empleado_id)
    del_puesto = [c for c in candidatos if c.puesto_id == puesto_celular]
    if len(del_puesto) == 1:
        return Identificacion(ResultadoIdentificacion.ENCONTRADO, del_puesto[0].empleado_id)
    return Identificacion(ResultadoIdentificacion.HOMONIMO)
