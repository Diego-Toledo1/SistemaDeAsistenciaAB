"""Segundo factor de los administradores: app de códigos y códigos de respaldo."""

from __future__ import annotations

import logging
import re
import secrets
from base64 import b32encode
from dataclasses import dataclass
from enum import Enum, auto

from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_variables
from django_otp import verify_token

from asistencia.auditoria.models import Bitacora
from asistencia.dispositivos.servicios import ALFABETO_CODIGO
from asistencia.seguridad import claves_app, limites
from asistencia.seguridad.cuentas import bloquear_cuenta
from asistencia.seguridad.limites import Intento
from asistencia.seguridad.models import AppCodigos, CodigoRespaldo

logger = logging.getLogger(__name__)

CANTIDAD_RESPALDO = 10
LARGO_RESPALDO = 10


CODIGO_INCORRECTO = (
    "El código no es correcto. Si acabas de usarlo, espera a que la app muestre otro."
)
_MENSAJE_DIA = (
    "Hubo demasiados códigos incorrectos hoy y la app no se acepta por ahora. "
    "Entra con un código de respaldo."
)


class Resultado(Enum):
    APP = auto()
    RESPALDO = auto()
    INCORRECTO = auto()
    BLOQUEADO = auto()


@dataclass(frozen=True)
class Comprobacion:
    resultado: Resultado
    error: str = ""

    @property
    def correcto(self) -> bool:
        return self.resultado in (Resultado.APP, Resultado.RESPALDO)

    @property
    def estado_http(self) -> int:
        return 429 if self.resultado is Resultado.BLOQUEADO else 200


class YaConfigurado(Exception):
    """La app vigente de la cuenta no es la de esta sesión."""


def app_de(usuario: User) -> AppCodigos | None:
    app: AppCodigos | None = AppCodigos.objects.filter(user=usuario, confirmed=True).first()
    return app


def legible(app: AppCodigos) -> bool:
    try:
        app.bin_key  # noqa: B018 (solo se comprueba que se pueda leer)
    except claves_app.ClaveIlegible:
        return False
    return True


def clave_legible(app: AppCodigos) -> str:
    return b32encode(app.bin_key).decode().rstrip("=")


@sensitive_variables()
def _hash_respaldo(usuario: User, codigo: str) -> str:
    return salted_hmac(
        "asistencia.codigo_respaldo", f"{usuario.pk}:{codigo}", algorithm="sha256"
    ).hexdigest()


def _parece_de_app(texto: str) -> bool:
    return re.fullmatch(r"[0-9]{6}", texto.replace(" ", "")) is not None


@sensitive_variables()
def codigo_de_app_valido(usuario: User, app: AppCodigos, texto: str) -> bool:
    if not _parece_de_app(texto):
        return False
    try:
        return verify_token(usuario, app.persistent_id, texto.replace(" ", "")) is not None
    except claves_app.ClaveIlegible:
        # Sin la llave no hay forma de comprobar: se rechaza y queda el respaldo.
        logger.error("La clave de la app no se puede leer (cuenta=%s)", usuario.pk)
        return False


def _rechazado(usuario: User, ambitos: list[tuple[str, Intento]], ip: str | None) -> None:
    logger.warning("Segundo factor rechazado (cuenta=%s, ip=%s)", usuario.pk, ip)
    for ambito, intento in ambitos:
        if intento is Intento.ULTIMO:
            limites.auditar_bloqueo(ambito, usuario, ip)


@sensitive_variables()
def comprobar(usuario: User, app: AppCodigos, texto: str, ip: str | None) -> Comprobacion:
    """Comprueba un código de la app vigente o de respaldo, con sus límites.

    La app y los respaldos se cuentan aparte: agotar los intentos de la app no
    impide entrar con un código de respaldo. La app tiene además un tope diario
    que un acceso correcto no reinicia (D-040).
    """
    clave = str(usuario.pk)
    de_app = _parece_de_app(texto)
    usados: list[tuple[str, Intento]] = []
    for ambito in ["admin_2fa_dia", "admin_2fa"] if de_app else ["admin_respaldo"]:
        intento = limites.intentar(ambito, clave)
        if intento is Intento.BLOQUEADO:
            if usados:  # no se comprobó nada: no gasta el tope diario
                limites.devolver("admin_2fa_dia", clave)
            return Comprobacion(
                Resultado.BLOQUEADO,
                _MENSAJE_DIA if ambito.endswith("_dia") else limites.mensaje_bloqueo(ambito),
            )
        usados.append((ambito, intento))
    if de_app:
        if codigo_de_app_valido(usuario, app, texto):
            limites.limpiar("admin_2fa", clave)
            limites.devolver("admin_2fa_dia", clave)
            return Comprobacion(Resultado.APP)
    elif usar_respaldo(usuario, texto, ip):
        limites.limpiar("admin_respaldo", clave)
        return Comprobacion(Resultado.RESPALDO)
    _rechazado(usuario, usados, ip)
    return Comprobacion(Resultado.INCORRECTO, CODIGO_INCORRECTO)


@sensitive_variables()
def comprobar_alta(usuario: User, app: AppCodigos, texto: str, ip: str | None) -> Comprobacion:
    """Comprueba el primer código de una app que se está configurando."""
    ambito, clave = "admin_2fa_alta", str(usuario.pk)
    intento = limites.intentar(ambito, clave)
    if intento is Intento.BLOQUEADO:
        return Comprobacion(Resultado.BLOQUEADO, limites.mensaje_bloqueo(ambito))
    if codigo_de_app_valido(usuario, app, texto):
        limites.limpiar(ambito, clave)
        return Comprobacion(Resultado.APP)
    _rechazado(usuario, [(ambito, intento)], ip)
    return Comprobacion(Resultado.INCORRECTO, CODIGO_INCORRECTO)


@sensitive_variables()
@transaction.atomic
def usar_respaldo(usuario: User, texto: str, ip: str | None) -> bool:
    codigo = texto.upper().replace(" ", "").replace("-", "")
    fila = (
        CodigoRespaldo.objects.select_for_update(of=("self",))
        .filter(usuario=usuario, codigo_hash=_hash_respaldo(usuario, codigo), usado_en=None)
        .first()
    )
    if fila is None:
        return False
    fila.usado_en = timezone.now()
    fila.save(update_fields=["usado_en"])
    Bitacora.objects.create(actor=usuario, accion="CODIGO_RESPALDO_USADO", ip=ip)
    return True


def respaldos_restantes(usuario: User) -> int:
    return CodigoRespaldo.objects.filter(usuario=usuario, usado_en=None).count()


@sensitive_variables()
@transaction.atomic
def generar_respaldos(usuario: User, ip: str | None) -> list[str]:
    """Códigos nuevos (los anteriores dejan de servir). Solo se muestran una vez."""
    bloquear_cuenta(usuario)  # falla si se restableció la contraseña
    codigos = [
        "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_RESPALDO))
        for _ in range(CANTIDAD_RESPALDO)
    ]
    CodigoRespaldo.objects.filter(usuario=usuario).delete()
    CodigoRespaldo.objects.bulk_create(
        CodigoRespaldo(usuario=usuario, codigo_hash=_hash_respaldo(usuario, c)) for c in codigos
    )
    Bitacora.objects.create(actor=usuario, accion="CODIGOS_RESPALDO_GENERADOS", ip=ip)
    return [f"{c[:5]}-{c[5:]}" for c in codigos]


@sensitive_variables()
@transaction.atomic
def confirmar_app(
    usuario: User, app: AppCodigos, *, app_de_sesion: int | None, ip: str | None
) -> list[str]:
    """Deja ``app`` como única app del usuario y devuelve códigos de respaldo nuevos.

    ``app_de_sesion`` es la app con la que se verificó esta sesión (``None`` si no
    se ha verificado). Se compara bajo el bloqueo: si otra sesión ya cambió la
    app, esta no puede borrarla ni dejar la cuenta sin segundo factor.
    """
    bloquear_cuenta(usuario)  # falla si se restableció la contraseña
    vigente = app_de(usuario)
    if (vigente.pk if vigente else None) != app_de_sesion:
        raise YaConfigurado
    if AppCodigos.objects.filter(pk=app.pk, confirmed=False).update(confirmed=True) != 1:
        raise YaConfigurado
    AppCodigos.objects.filter(user=usuario).exclude(pk=app.pk).delete()
    Bitacora.objects.create(actor=usuario, accion="SEGUNDO_FACTOR_CONFIGURADO", ip=ip)
    return generar_respaldos(usuario, ip)
