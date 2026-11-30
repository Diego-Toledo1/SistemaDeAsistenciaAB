"""Alta de administradores y contraseñas temporales (P-016, D-041).

La contraseña temporal solo existe en claro en el valor que devuelven
``crear_administrador`` y ``restablecer``.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.dispositivos.servicios import ALFABETO_CODIGO
from asistencia.seguridad.models import ContrasenaTemporal

GRUPO = "Administradores"
# Mínimo privilegio: lo que el admin permite hoy (D-031).
PERMISOS = [
    ("dispositivos", "add_codigoactivacion"),
    ("dispositivos", "view_codigoactivacion"),
    ("dispositivos", "view_dispositivo"),
    ("dispositivos", "change_dispositivo"),
]


class CuentaInvalida(Exception):
    """No se puede crear o restablecer esa cuenta."""


class TemporalInvalida(Exception):
    """La contraseña temporal venció o ya se usó."""


class ContrasenaCambiada(Exception):
    """La contraseña de la cuenta cambió mientras se atendía la petición."""


def temporal_pendiente(usuario: User) -> bool:
    return ContrasenaTemporal.objects.filter(usuario=usuario).exists()


@sensitive_variables()
def _emitir(usuario: User, accion: str) -> str:
    texto = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(8))
    clave = f"{texto[:4]}-{texto[4:]}"
    usuario.set_password(clave)
    usuario.save()
    ContrasenaTemporal.objects.update_or_create(
        usuario=usuario,
        defaults={
            "hash_emitido": usuario.password,
            "vence_en": timezone.now() + timedelta(hours=settings.ADMIN_TEMPORAL_HORAS),
            "usada_en": None,
        },
    )
    Bitacora.objects.create(
        accion=accion,
        objeto_tipo="User",
        objeto_id=str(usuario.pk),
        detalle={"origen": "servidor"},
    )
    return clave


def _grupo() -> Group:
    grupo, _ = Group.objects.get_or_create(name=GRUPO)
    permisos = [
        Permission.objects.get(content_type__app_label=app, codename=codigo)
        for app, codigo in PERMISOS
    ]
    grupo.permissions.set(permisos)
    return grupo


@sensitive_variables()
@transaction.atomic
def crear_administrador(nombre: str) -> tuple[str, str]:
    """Crea la cuenta; devuelve su nombre, ya normalizado, y la contraseña temporal."""
    nombre = User.normalize_username(nombre)
    # Los límites y la auditoría no distinguen mayúsculas.
    if User.objects.filter(username__iexact=nombre).exists():
        raise CuentaInvalida("Ya existe una cuenta con ese nombre.")
    usuario = User(username=nombre, is_staff=True)
    usuario.set_unusable_password()
    usuario.full_clean(exclude=["password"])
    clave = _emitir(usuario, "ADMINISTRADOR_CREADO")
    usuario.groups.add(_grupo())
    return usuario.username, clave


def _cuenta_para_restablecer(nombre: str) -> User:
    nombre = User.normalize_username(nombre)
    activas = User.objects.select_for_update(no_key=True).filter(is_staff=True, is_active=True)
    exacta = activas.filter(username=nombre).first()
    if exacta is not None:
        return exacta
    parecidas = list(activas.filter(username__iexact=nombre)[:2])
    if len(parecidas) != 1:
        raise CuentaInvalida("No hay una única cuenta de administrador activa con ese nombre.")
    return parecidas[0]


@sensitive_variables()
@transaction.atomic
def restablecer(nombre: str) -> tuple[str, str]:
    """Nombre de la cuenta y su nueva contraseña temporal; cierra sus sesiones abiertas."""
    usuario = _cuenta_para_restablecer(nombre)
    return usuario.username, _emitir(usuario, "CONTRASENA_RESTABLECIDA")


@sensitive_variables()
def aviso(nombre: str, clave: str) -> str:
    horas = settings.ADMIN_TEMPORAL_HORAS
    return (
        f"Cuenta: {nombre}\n"
        f"Contraseña temporal: {clave} (con mayúsculas y guion)\n"
        f"Sirve para un solo acceso y vence en {horas} horas. No se volverá a mostrar.\n"
        "Entrégala en persona o por un medio privado."
    )


def bloquear_cuenta(usuario: User) -> User:
    """La cuenta, bloqueada. Falla si su contraseña cambió desde que se leyó ``usuario``."""
    actual = User.objects.select_for_update(no_key=True).get(pk=usuario.pk)
    if actual.password != usuario.password:
        raise ContrasenaCambiada
    return actual


@transaction.atomic
def canjear_temporal(usuario: User, ip: str | None) -> None:
    """Gasta la contraseña temporal al entrar. No hace nada si la cuenta no tiene."""
    if not temporal_pendiente(usuario):
        return
    actual = bloquear_cuenta(usuario)
    fila = ContrasenaTemporal.objects.filter(usuario=usuario).first()
    ahora = timezone.now()
    if fila is None or fila.usada_en is not None or ahora >= fila.vence_en:
        raise TemporalInvalida
    # Django puede reescribir el hash al comprobar la contraseña; no basta con
    # que coincida el que acaba de leer esta petición.
    if fila.hash_emitido != actual.password:
        raise TemporalInvalida
    fila.usada_en = ahora
    fila.save(update_fields=["usada_en"])
    Bitacora.objects.create(
        actor=usuario,
        accion="CONTRASENA_TEMPORAL_USADA",
        objeto_tipo="User",
        objeto_id=str(usuario.pk),
        ip=ip,
    )


@sensitive_variables()
@transaction.atomic
def guardar_contrasena(usuario: User, clave: str, ip: str | None, *, desde_temporal: bool) -> User:
    """Contraseña propia, ya validada. Termina la temporal, si la había.

    Lanza ``ContrasenaCambiada`` si otro proceso la cambió antes (por ejemplo, un
    restablecimiento): una sesión anterior no puede anularlo.
    """
    actual = bloquear_cuenta(usuario)
    fila = ContrasenaTemporal.objects.filter(usuario=actual).first()
    if desde_temporal:
        vigente = fila is not None and fila.usada_en and fila.hash_emitido == actual.password
    else:
        vigente = fila is None
    if not vigente:
        raise ContrasenaCambiada
    actual.set_password(clave)
    actual.save(update_fields=["password"])
    ContrasenaTemporal.objects.filter(usuario=actual).delete()
    Bitacora.objects.create(
        actor=actual,
        accion="CONTRASENA_CAMBIADA",
        objeto_tipo="User",
        objeto_id=str(actual.pk),
        ip=ip,
    )
    return actual
