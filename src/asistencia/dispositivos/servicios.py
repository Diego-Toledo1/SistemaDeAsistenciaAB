"""Activación, suspensión, revocación y reconocimiento de los celulares del puesto.

Suspender y reactivar (D-076, D-127) y revocar piden motivo: queda en el historial
del celular con su autor; a la bitácora va sin el motivo.

El código de activación y el token solo existen en claro en el valor que
devuelven ``generar_codigo`` y ``activar``: nunca se guardan ni se registran.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.dispositivos.models import (
    CodigoActivacion,
    Dispositivo,
    MovimientoCelular,
    TipoMovimientoCelular,
)
from asistencia.personal.empleados import DatosInvalidos, revisar_motivo

# Sin 0/O ni 1/I, que se confunden al copiarlos a mano (32 símbolos).
ALFABETO_CODIGO = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
LARGO_CODIGO = 8
BYTES_TOKEN = 32
_LARGO_MAXIMO_TOKEN = 100


class PuestoInactivo(Exception):
    """No se generan códigos para un puesto inactivo."""


class CodigoInvalido(Exception):
    """El código no existe, venció, ya se usó o su puesto está inactivo.

    Es una sola excepción a propósito: quien escribe el código no debe saber cuál.
    """


@dataclass(frozen=True)
class CodigoGenerado:
    registro: CodigoActivacion
    codigo: str = field(repr=False)


@dataclass(frozen=True)
class CelularActivado:
    dispositivo: Dispositivo
    token: str = field(repr=False)


@sensitive_variables()
def normalizar_codigo(texto: str) -> str | None:
    """El código como se generó, o ``None`` si no puede ser un código."""
    if not texto.isascii():  # "ß".upper() es "SS"
        return None
    codigo = texto.upper().replace(" ", "").replace("-", "")
    if len(codigo) != LARGO_CODIGO or not set(codigo) <= set(ALFABETO_CODIGO):
        return None
    return codigo


@sensitive_variables()
def _hash_codigo(codigo: str) -> str:
    # Con llave: son 40 bits, y un hash simple se podría revertir por fuerza
    # bruta teniendo solo la base de datos.
    return salted_hmac("asistencia.codigo_activacion", codigo, algorithm="sha256").hexdigest()


@sensitive_variables()
def _hash_token(token: str) -> str:
    # 256 bits aleatorios: no necesita sal ni un hash lento.
    return hashlib.sha256(token.encode()).hexdigest()


@sensitive_variables()
@transaction.atomic
def generar_codigo(puesto: Puesto, actor: User, ip: str | None = None) -> CodigoGenerado:
    puesto = Puesto.objects.select_for_update(no_key=True).get(pk=puesto.pk)
    if not puesto.activo:
        raise PuestoInactivo
    codigo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))
    registro = CodigoActivacion.objects.create(
        puesto=puesto,
        codigo_hash=_hash_codigo(codigo),
        creado_por=actor,
        expira_en=timezone.now() + timedelta(minutes=settings.CELULAR_CODIGO_MINUTOS),
    )
    Bitacora.objects.create(
        actor=actor,
        accion="CODIGO_ACTIVACION_GENERADO",
        objeto_tipo="CodigoActivacion",
        objeto_id=str(registro.pk),
        detalle={"puesto_id": puesto.pk},
        ip=ip,
    )
    return CodigoGenerado(registro=registro, codigo=codigo)


@sensitive_variables()
@transaction.atomic
def activar(texto: str, ip: str | None = None) -> CelularActivado:
    """Canjea el código por un celular activado. Lanza ``CodigoInvalido``."""
    codigo = normalizar_codigo(texto)
    if codigo is None:
        raise CodigoInvalido
    # El bloqueo de la fila impide que dos celulares canjeen el mismo código.
    registro = (
        CodigoActivacion.objects.select_for_update()
        .filter(codigo_hash=_hash_codigo(codigo))
        .first()
    )
    ahora = timezone.now()
    if registro is None or registro.usado_en is not None or ahora >= registro.expira_en:
        raise CodigoInvalido
    # Bloquear el puesto evita dos celulares con el mismo número.
    puesto = Puesto.objects.select_for_update(no_key=True).get(pk=registro.puesto_id)
    if not puesto.activo:
        raise CodigoInvalido

    token = secrets.token_urlsafe(BYTES_TOKEN)
    dispositivo = Dispositivo.objects.create(
        puesto=puesto,
        nombre=f"Celular {puesto.dispositivos.count() + 1}",
        token_hash=_hash_token(token),
        activado_en=ahora,
    )
    registro.usado_en = ahora
    registro.dispositivo = dispositivo
    registro.save(update_fields=["usado_en", "dispositivo"])
    Bitacora.objects.create(
        accion="CELULAR_ACTIVADO",
        objeto_tipo="Dispositivo",
        objeto_id=str(dispositivo.pk),
        detalle={"puesto_id": puesto.pk, "codigo_id": str(registro.pk)},
        ip=ip,
    )
    return CelularActivado(dispositivo=dispositivo, token=token)


def _cambiar(
    pk: uuid.UUID | str,
    tipo: TipoMovimientoCelular,
    texto_motivo: str,
    actor: User,
    ip: str | None,
) -> bool:
    """Suspende, reactiva o revoca. ``False`` si ya estaba así (doble envío)."""
    motivo = revisar_motivo(texto_motivo)
    actual = Dispositivo.objects.select_for_update().filter(pk=pk).first()
    if actual is None:
        raise DatosInvalidos("Ese celular no existe.")
    if actual.revocado:
        if tipo is TipoMovimientoCelular.REVOCADO:
            return False
        raise DatosInvalidos("Este celular está revocado: ya no se puede usar.")
    ahora = timezone.now()
    if tipo is TipoMovimientoCelular.SUSPENDIDO:
        if actual.suspendido:
            return False
        actual.suspendido_en = ahora
        campos, accion = ["suspendido_en"], "CELULAR_SUSPENDIDO"
    elif tipo is TipoMovimientoCelular.REACTIVADO:
        if not actual.suspendido:
            return False
        actual.suspendido_en = None
        campos, accion = ["suspendido_en"], "CELULAR_REACTIVADO"
    else:
        actual.revocado_en = ahora
        campos, accion = ["revocado_en"], "CELULAR_REVOCADO"
    actual.save(update_fields=campos)
    MovimientoCelular.objects.create(dispositivo=actual, tipo=tipo, motivo=motivo, autor=actor)
    Bitacora.objects.create(
        actor=actor,
        accion=accion,
        objeto_tipo="Dispositivo",
        objeto_id=str(actual.pk),
        detalle={"puesto_id": actual.puesto_id},
        ip=ip,
    )
    return True


@transaction.atomic
def suspender(pk: uuid.UUID | str, texto_motivo: str, actor: User, ip: str | None = None) -> bool:
    """Deja de checar hasta que se reactive; no hace falta un código nuevo."""
    return _cambiar(pk, TipoMovimientoCelular.SUSPENDIDO, texto_motivo, actor, ip)


@transaction.atomic
def reactivar(pk: uuid.UUID | str, texto_motivo: str, actor: User, ip: str | None = None) -> bool:
    return _cambiar(pk, TipoMovimientoCelular.REACTIVADO, texto_motivo, actor, ip)


@transaction.atomic
def revocar(pk: uuid.UUID | str, texto_motivo: str, actor: User, ip: str | None = None) -> bool:
    """Para siempre (robo o pérdida). Para volver a usarlo se activa con un código nuevo."""
    return _cambiar(pk, TipoMovimientoCelular.REVOCADO, texto_motivo, actor, ip)


@sensitive_variables()
def celular_de_token(token: str) -> Dispositivo | None:
    """El celular de ese token; ``None`` si está revocado o su puesto, inactivo.

    Un celular suspendido sí se devuelve: quien lo use decide (el acceso del
    celular muestra el aviso de suspendido)."""
    if not token or len(token) > _LARGO_MAXIMO_TOKEN:
        return None
    return (
        Dispositivo.objects.select_related("puesto")
        .filter(token_hash=_hash_token(token), revocado_en__isnull=True, puesto__activo=True)
        .first()
    )
