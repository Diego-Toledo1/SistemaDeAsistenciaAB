"""Administradores (D-107, D-132): ver y desactivar desde el panel; reactivar desde
el servidor, con una contraseña temporal nueva.

Desactivar pide el código de la app (o uno de respaldo) de quien lo hace. No se
desactiva uno mismo ni al último administrador activo. Una cuenta desactivada ya
no entra ni usa sus sesiones abiertas: Django no autentica cuentas inactivas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.personal.empleados import DatosInvalidos, revisar_motivo
from asistencia.seguridad import cuentas, segundo_factor
from asistencia.seguridad.models import MovimientoAdministrador, TipoMovimientoAdministrador

_CANDADO: Final = 7_100_005
_BITACORA: Final = {
    TipoMovimientoAdministrador.DESACTIVADO: "ADMINISTRADOR_DESACTIVADO",
    TipoMovimientoAdministrador.REACTIVADO: "ADMINISTRADOR_REACTIVADO",
}

A_SI_MISMO: Final = "No puedes desactivar tu propia cuenta: pídeselo a otro administrador."
ULTIMO: Final = "Es el último administrador activo: el sistema se quedaría sin administradores."
SIN_APP: Final = "Tu cuenta no tiene la app de códigos configurada."


@dataclass(frozen=True, slots=True)
class Administrador:
    usuario: User
    app: bool
    respaldos: int
    temporal: bool
    ultimo_movimiento: MovimientoAdministrador | None

    @property
    def ultimo_acceso(self) -> datetime | None:
        return self.usuario.last_login


def administradores() -> list[Administrador]:
    """Todas las cuentas de administrador: primero las activas, por nombre."""
    usuarios = list(User.objects.filter(is_staff=True).order_by("-is_active", "username"))
    ultimos: dict[int, MovimientoAdministrador] = {}
    for m in MovimientoAdministrador.objects.filter(usuario__in=usuarios).select_related("autor"):
        ultimos.setdefault(m.usuario_id, m)  # ya viene del más reciente al más viejo
    return [
        Administrador(
            usuario=u,
            app=segundo_factor.app_de(u) is not None,
            respaldos=segundo_factor.respaldos_restantes(u),
            temporal=cuentas.temporal_pendiente(u),
            ultimo_movimiento=ultimos.get(u.pk),
        )
        for u in usuarios
    ]


def _candado() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_CANDADO])


def _anotar(
    tipo: TipoMovimientoAdministrador,
    usuario: User,
    motivo: str,
    autor: User | None,
    ip: str | None,
) -> None:
    MovimientoAdministrador.objects.create(usuario=usuario, tipo=tipo, motivo=motivo, autor=autor)
    Bitacora.objects.create(
        actor=autor,
        accion=_BITACORA[tipo],
        objeto_tipo="User",
        objeto_id=str(usuario.pk),
        detalle={"origen": "panel" if autor else "servidor"},
        ip=ip,
    )


def revisar(pk: int, actor: User) -> User:
    """La cuenta, si se puede desactivar ahora (para mostrar la confirmación)."""
    usuario = User.objects.filter(pk=pk, is_staff=True).first()
    if usuario is None:
        raise DatosInvalidos("Esa cuenta no es de un administrador.")
    if usuario.pk == actor.pk:
        raise DatosInvalidos(A_SI_MISMO)
    return usuario


@sensitive_variables("codigo")
def desactivar(pk: int, texto_motivo: str, codigo: str, actor: User, ip: str | None = None) -> bool:
    """``False`` si ya estaba desactivada (doble envío).

    El código se comprueba bajo el candado y en una transacción que se confirma
    aunque sea incorrecto: así el intento cuenta para el límite (D-040) y no se
    gasta un código de respaldo en una cuenta que otro ya desactivó.
    """
    revisar(pk, actor)
    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    app = segundo_factor.app_de(actor)
    if app is None:
        raise DatosInvalidos(SIN_APP)
    if not codigo.strip():
        errores["codigo"] = "Escribe el código de tu app."
    if errores:  # sin gastar un intento ni un código de respaldo
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    error_codigo = ""
    with transaction.atomic():
        _candado()
        # Bajo el candado: dos administradores no se desactivan uno al otro a la vez.
        if not User.objects.filter(pk=actor.pk, is_active=True, is_staff=True).exists():
            raise DatosInvalidos("Tu cuenta ya no está activa.")
        usuario = User.objects.select_for_update().get(pk=pk)
        if not usuario.is_active:
            return False
        if not User.objects.filter(is_staff=True, is_active=True).exclude(pk=pk).exists():
            raise DatosInvalidos(ULTIMO)
        r = segundo_factor.comprobar(actor, app, codigo.strip(), ip)
        if r.correcto:
            usuario.is_active = False
            usuario.save(update_fields=["is_active"])
            _anotar(TipoMovimientoAdministrador.DESACTIVADO, usuario, motivo, actor, ip)
        else:
            error_codigo = r.error  # se lanza ya confirmado el intento
    if error_codigo:
        raise DatosInvalidos(error_codigo, "codigo")
    return True


@sensitive_variables()
@transaction.atomic
def reactivar(nombre: str, texto_motivo: str) -> tuple[str, str]:
    """Desde el servidor: activa la cuenta con una contraseña temporal nueva (la
    anterior ya no sirve). Devuelve su nombre y la contraseña temporal."""
    motivo = revisar_motivo(texto_motivo)
    nombre = User.normalize_username(nombre)
    _candado()
    cuentas_staff = User.objects.select_for_update().filter(is_staff=True)
    usuario = cuentas_staff.filter(username=nombre).first()
    if usuario is None:  # sin distinguir mayúsculas, solo si hay una sola
        parecidas = list(cuentas_staff.filter(username__iexact=nombre)[:2])
        if len(parecidas) != 1:
            raise cuentas.CuentaInvalida("No hay una única cuenta de administrador con ese nombre.")
        usuario = parecidas[0]
    if usuario.is_active:
        raise cuentas.CuentaInvalida("Esa cuenta ya está activa.")
    usuario.is_active = True
    usuario.save(update_fields=["is_active"])
    _anotar(TipoMovimientoAdministrador.REACTIVADO, usuario, motivo, None, None)
    return cuentas.restablecer(usuario.username)
