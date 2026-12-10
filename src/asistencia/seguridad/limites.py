"""Límite de intentos en la base de datos, para que valga entre varios procesos.

El intento se cuenta ANTES de comprobar la credencial: así, muchas peticiones
simultáneas no pasan del límite. Si resultó correcta, se llama a ``limpiar``.
"""

from __future__ import annotations

from datetime import timedelta
from enum import Enum, auto

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from asistencia.auditoria.models import Bitacora
from asistencia.seguridad.models import LimiteIntentos


class Intento(Enum):
    PERMITIDO = auto()
    ULTIMO = auto()  # permitido; si falla, queda bloqueado
    BLOQUEADO = auto()


def _hash(ambito: str, clave: str) -> str:
    return salted_hmac(f"asistencia.limite.{ambito}", clave, algorithm="sha256").hexdigest()


@transaction.atomic
def intentar(ambito: str, clave: str) -> Intento:
    regla = settings.LIMITES_INTENTOS[ambito]
    ahora = timezone.now()
    # Con candado desde que se lee: la limpieza diaria no la puede borrar a medias.
    fila, _ = LimiteIntentos.objects.select_for_update().get_or_create(
        ambito=ambito, clave_hash=_hash(ambito, clave)
    )
    if fila.bloqueado_hasta is not None and ahora < fila.bloqueado_hasta:
        return Intento.BLOQUEADO
    ventana = timedelta(minutes=regla["ventana_min"])
    if fila.bloqueado_hasta is not None:  # bloqueo cumplido: se empieza de cero
        fila.momentos, fila.bloqueado_hasta = [], None
    # Ventana deslizante: solo cuentan los intentos de los últimos minutos.
    fila.momentos = [m for m in fila.momentos if ahora < m + ventana] + [ahora]
    ultimo = len(fila.momentos) >= regla["intentos"]
    if ultimo:
        fila.bloqueado_hasta = ahora + timedelta(minutes=regla["bloqueo_min"])
    fila.save()
    return Intento.ULTIMO if ultimo else Intento.PERMITIDO


def limpiar(ambito: str, clave: str) -> None:
    LimiteIntentos.objects.filter(ambito=ambito, clave_hash=_hash(ambito, clave)).update(
        momentos=[], bloqueado_hasta=None
    )


@transaction.atomic
def devolver(ambito: str, clave: str) -> None:
    """Descuenta un intento que resultó correcto, sin perdonar los fallos anteriores."""
    fila = (
        LimiteIntentos.objects.select_for_update()
        .filter(ambito=ambito, clave_hash=_hash(ambito, clave))
        .first()
    )
    if fila is None or not fila.momentos:
        return
    fila.momentos.pop()
    if len(fila.momentos) < settings.LIMITES_INTENTOS[ambito]["intentos"]:
        fila.bloqueado_hasta = None
    fila.save()


def auditar_bloqueo(ambito: str, usuario: User | None, ip: str | None) -> None:
    Bitacora.objects.create(
        accion="ACCESO_BLOQUEADO",
        objeto_tipo="User" if usuario else "",
        objeto_id=str(usuario.pk) if usuario else "",
        detalle={"ambito": ambito},
        ip=ip,
    )


def mensaje_bloqueo(ambito: str) -> str:
    minutos = settings.LIMITES_INTENTOS[ambito]["bloqueo_min"]
    return f"Demasiados intentos. Espera {minutos} minutos y vuelve a intentar."
