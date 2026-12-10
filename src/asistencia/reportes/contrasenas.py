"""Contraseña mensual de los reportes (D-134, D-143).

- Una por mes, el **mes en que se exporta** (hora del centro del país).
- La genera el sistema con ``secrets``: 16 caracteres de un alfabeto sin letras
  ni números que se confundan (unos 80 bits), en grupos de 4 para dictarla.
- Se guarda cifrada (AES-256-GCM) con la llave ``REPORTES_LLAVE``, que vive
  fuera de la base. Sin llave no se exporta.
- Nunca va a la bitácora, a los logs, a nombres de archivo ni a URLs.
- Si la llave se pierde, se pide un reemplazo (D-145): versión nueva del mes.
"""

from __future__ import annotations

import base64
import binascii
import secrets
from dataclasses import dataclass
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


class LlaveDistinta(SinLlave):
    """La llave es válida pero no abre la contraseña guardada del mes."""


class NoHaceFalta(Exception):
    """Se pidió un reemplazo que no corresponde."""


SIN_LLAVE = (
    "Falta configurar en el servidor la llave que protege la contraseña de los reportes"
    " (REPORTES_LLAVE). Mientras tanto no se puede exportar."
)
LLAVE_DISTINTA = (
    "La llave del servidor no abre la contraseña guardada de este mes (¿se perdió o se cambió"
    " la llave?). Un administrador puede pedir una contraseña nueva en Reportes, con su"
    " contraseña de entrada."
)
NO_HACE_FALTA = "La contraseña de este mes se puede leer: no hace falta pedir otra."
YA_REEMPLAZADA = (
    "Otro administrador acaba de pedir la contraseña nueva. Vuelve a Reportes para verla."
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


def _asociado(año: int, mes: int, version: int) -> bytes:
    return f"reportes:{año:04d}-{mes:02d}:v{version}".encode()


def reemplazos_permitidos() -> int:
    return int(getattr(settings, "REPORTES_REEMPLAZOS_MES", 2))


@dataclass(frozen=True, slots=True)
class EstadoMes:
    hay_llave: bool
    abre: bool  # la llave abre la contraseña vigente (o todavía no hay)
    reemplazos: int  # reemplazos ya hechos este mes
    permitidos: int

    @property
    def restantes(self) -> int:
        return max(self.permitidos - self.reemplazos, 0)

    @property
    def fuera_del_limite(self) -> bool:
        """El siguiente reemplazo ya pasaría del límite del mes (se permite con aviso)."""
        return self.reemplazos >= self.permitidos


def _vigente(año: int, mes: int) -> ContrasenaMensual | None:
    return ContrasenaMensual.objects.filter(año=año, mes=mes).order_by("-version").first()


def _abrir(aes: AESGCM, fila: ContrasenaMensual) -> str:
    try:
        return aes.decrypt(
            bytes(fila.nonce), bytes(fila.cifrada), _asociado(fila.año, fila.mes, fila.version)
        ).decode()
    except InvalidTag:
        raise LlaveDistinta(LLAVE_DISTINTA) from None


def estado(año: int, mes: int) -> EstadoMes:
    fila = _vigente(año, mes)
    reemplazos = fila.version - 1 if fila else 0
    try:
        aes = _llave()
    except SinLlave:
        return EstadoMes(False, False, reemplazos, reemplazos_permitidos())
    abre = True
    if fila is not None:
        try:
            _abrir(aes, fila)
        except LlaveDistinta:
            abre = False
    return EstadoMes(True, abre, reemplazos, reemplazos_permitidos())


def _guardar(aes: AESGCM, año: int, mes: int, version: int) -> str:
    texto = nueva()
    nonce = secrets.token_bytes(12)
    with transaction.atomic():
        ContrasenaMensual.objects.create(
            año=año,
            mes=mes,
            version=version,
            nonce=nonce,
            cifrada=aes.encrypt(nonce, texto.encode(), _asociado(año, mes, version)),
        )
    return texto


@sensitive_variables()
def del_mes(año: int, mes: int) -> str:
    """La contraseña vigente de ese mes; la crea si todavía no existe."""
    aes = _llave()
    for _ in range(2):  # si dos exportaciones la crean a la vez, la segunda la lee
        fila = _vigente(año, mes)
        if fila is not None:
            return _abrir(aes, fila)
        try:
            return _guardar(aes, año, mes, 1)
        except IntegrityError:
            continue
    raise LlaveDistinta(LLAVE_DISTINTA)


@sensitive_variables()
def reemplazar(año: int, mes: int) -> tuple[str, int]:
    """Contraseña nueva para el mes cuando la llave ya no abre la vigente (D-145).

    Devuelve la contraseña y su versión. Solo se permite si de verdad hace
    falta: con una llave válida que no abre la contraseña guardada.
    """
    aes = _llave()
    fila = _vigente(año, mes)
    if fila is None:
        raise NoHaceFalta(NO_HACE_FALTA)
    try:
        _abrir(aes, fila)
    except LlaveDistinta:
        pass
    else:
        raise NoHaceFalta(NO_HACE_FALTA)
    try:
        return _guardar(aes, año, mes, fila.version + 1), fila.version + 1
    except IntegrityError:
        # Otro administrador la reemplazó al mismo tiempo: vale la suya.
        raise NoHaceFalta(YA_REEMPLAZADA) from None
