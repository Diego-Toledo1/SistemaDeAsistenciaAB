from __future__ import annotations

import time
from typing import Any

from django.contrib.auth.models import User
from django.test import Client
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.seguridad.models import AppCodigos


def cliente_verificado(usuario: User) -> Client:
    """Cliente con contraseña y segundo factor ya pasados."""
    app = AppCodigos.objects.create(user=usuario, name="app", confirmed=True)
    cliente = Client()
    cliente.force_login(usuario)
    sesion = cliente.session
    sesion[DEVICE_ID_SESSION_KEY] = app.persistent_id
    sesion.save()
    return cliente


def _clave(app: TOTPDevice) -> bytes:
    """La clave en binario, cifrada o no (se lee con el proxy que la descifra)."""
    return bytes(AppCodigos.objects.get(pk=app.pk).bin_key)


def codigo_app(app: TOTPDevice) -> str:
    totp = TOTP(_clave(app), app.step, app.t0, app.digits, app.drift)
    totp.time = time.time()
    return f"{totp.token():06d}"


def codigo_malo(app: TOTPDevice) -> str:
    """Seis dígitos que la app no aceptaría ahora ni en los próximos minutos."""
    validos = set()
    for paso in range(-4, 5):
        totp = TOTP(_clave(app), app.step, app.t0, app.digits, app.drift)
        totp.time = time.time() + paso * app.step
        validos.add(totp.token())
    return next(f"{n:06d}" for n in range(1000) if n not in validos)


def a_mediodia() -> Any:
    """Reloj de todo Python a las 12:00 de hoy, hora del centro (sigue avanzando).

    Para pruebas que comparan "hoy" de zonas distintas: cerca de medianoche el
    día del puesto (por ejemplo, Cancún) ya no es el del centro y la prueba
    esperaría otra fecha. El sistema hace bien en usar el día del puesto.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import time_machine

    hoy = datetime.now(ZoneInfo("America/Mexico_City"))
    return time_machine.travel(hoy.replace(hour=12, minute=0, second=0, microsecond=0), tick=True)
