"""Cifrado de la clave de la app del segundo factor en la base.

La clave secreta de cada app de códigos se guarda cifrada (AES-256-GCM) con la
llave ``SEGUNDO_FACTOR_LLAVE``, que vive fuera de la base, y el usuario como
dato asociado: una copia de la base sola no basta para generar códigos, y una
clave no se puede pasar a otra cuenta.

Las claves guardadas antes en claro (hexadecimal) siguen sirviendo; se cifran
al usarse o con ``manage.py cifrar_segundo_factor``. Sin llave configurada, las
nuevas se guardan en claro como antes y ``check --deploy`` lo avisa.
"""

from __future__ import annotations

import base64
import binascii
import secrets
from binascii import unhexlify
from typing import Final

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.views.decorators.debug import sensitive_variables

PREFIJO: Final = "c1:"


class ClaveIlegible(Exception):
    """La clave está cifrada y la llave del servidor falta o no la abre."""


def leer_llave(texto: str) -> bytes | None:
    """32 bytes en base64, o ``None`` si está vacía. Otra cosa es un error."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        llave = base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError):
        llave = b""
    if len(llave) != 32:
        raise ValueError("Debe ser de 32 bytes en base64.")
    return llave


def _aes() -> AESGCM | None:
    llave = leer_llave(getattr(settings, "SEGUNDO_FACTOR_LLAVE", ""))
    return AESGCM(llave) if llave else None


def hay_llave() -> bool:
    return _aes() is not None


def cifrada(guardada: str) -> bool:
    return guardada.startswith(PREFIJO)


def _asociado(usuario_id: int) -> bytes:
    return f"segundo_factor:{usuario_id}".encode()


@sensitive_variables()
def cifrar(clave_hex: str, usuario_id: int) -> str:
    """De hexadecimal en claro a "c1:<base64>". Sin llave la deja igual."""
    aes = _aes()
    if aes is None or cifrada(clave_hex):
        return clave_hex
    nonce = secrets.token_bytes(12)
    datos = aes.encrypt(nonce, unhexlify(clave_hex.encode()), _asociado(usuario_id))
    return PREFIJO + base64.b64encode(nonce + datos).decode()


@sensitive_variables()
def descifrar(guardada: str, usuario_id: int) -> bytes:
    if not cifrada(guardada):
        return unhexlify(guardada.encode())
    aes = _aes()
    if aes is None:
        raise ClaveIlegible("Falta SEGUNDO_FACTOR_LLAVE.")
    try:
        crudo = base64.b64decode(guardada[len(PREFIJO) :], validate=True)
        return aes.decrypt(crudo[:12], crudo[12:], _asociado(usuario_id))
    except (InvalidTag, binascii.Error, ValueError):  # otra llave o dato alterado
        raise ClaveIlegible("SEGUNDO_FACTOR_LLAVE no abre esta clave.") from None
