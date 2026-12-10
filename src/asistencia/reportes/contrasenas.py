"""Contraseña mensual de los reportes (D-134, D-143).

- Una por mes, el **mes en que se exporta** (hora del centro del país).
- La genera el sistema con ``secrets``: 16 caracteres de un alfabeto sin letras
  ni números que se confundan (unos 80 bits), en grupos de 4 para dictarla.
- Se guarda cifrada (AES-256-GCM) con la llave ``REPORTES_LLAVE``, que vive
  fuera de la base. Sin llave no se exporta.
- Nunca va a la bitácora, a los logs, a nombres de archivo ni a URLs.
"""

from __future__ import annotations

import base64
import binascii
import secrets
from datetime import datetime
from typing import Final
from zoneinfo import ZoneInfo

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.db import IntegrityError, transaction
from django.views.decorators.debug import sensitive_variables

from asistencia.reportes.models import ContrasenaMensual

ALFABETO: Final = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin I, L, O, 0 ni 1
GRUPOS: Final = 4
POR_GRUPO: Final = 4
_ZONA: Final = ZoneInfo("America/Mexico_City")


class SinLlave(Exception):
    """El servidor no tiene una llave válida: no se exporta."""


SIN_LLAVE = (
    "Falta configurar en el servidor la llave que protege la contraseña de los reportes"
    " (REPORTES_LLAVE). Mientras tanto no se puede exportar."
)
LLAVE_DISTINTA = (
    "La llave del servidor no abre la contraseña guardada de este mes (¿se cambió la llave?)."
    " No se puede exportar."
)


def _llave() -> AESGCM:
    texto = getattr(settings, "REPORTES_LLAVE", "")
    try:
        llave = base64.b64decode(texto, validate=True) if texto else b""
    except (binascii.Error, ValueError):
        llave = b""
    if len(llave) != 32:
        raise SinLlave(SIN_LLAVE)
    return AESGCM(llave)


def hay_llave() -> bool:
    try:
        _llave()
    except SinLlave:
        return False
    return True


def mes_de(ahora: datetime) -> tuple[int, int]:
    """El mes de la contraseña: el de la fecha de exportación, en el centro."""
    local = ahora.astimezone(_ZONA)
    return local.year, local.month


@sensitive_variables()
def nueva() -> str:
    """Contraseña nueva: "K7QM-9TXR-4BWE-HN3P"."""
    letras = "".join(secrets.choice(ALFABETO) for _ in range(GRUPOS * POR_GRUPO))
    return "-".join(letras[i : i + POR_GRUPO] for i in range(0, len(letras), POR_GRUPO))


def _asociado(año: int, mes: int) -> bytes:
    return f"reportes:{año:04d}-{mes:02d}".encode()


@sensitive_variables()
def del_mes(año: int, mes: int) -> str:
    """La contraseña de ese mes; la crea si todavía no existe."""
    aes = _llave()
    for _ in range(2):  # si dos exportaciones la crean a la vez, la segunda la lee
        guardada = ContrasenaMensual.objects.filter(año=año, mes=mes).first()
        if guardada is not None:
            try:
                return aes.decrypt(
                    bytes(guardada.nonce), bytes(guardada.cifrada), _asociado(año, mes)
                ).decode()
            except InvalidTag:
                raise SinLlave(LLAVE_DISTINTA) from None
        texto = nueva()
        nonce = secrets.token_bytes(12)
        try:
            with transaction.atomic():
                ContrasenaMensual.objects.create(
                    año=año,
                    mes=mes,
                    nonce=nonce,
                    cifrada=aes.encrypt(nonce, texto.encode(), _asociado(año, mes)),
                )
        except IntegrityError:
            continue
        return texto
    raise SinLlave(LLAVE_DISTINTA)
