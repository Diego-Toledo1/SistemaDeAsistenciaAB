"""Quién entra al panel y con qué cabeceras se sirve (P-005, parte 3).

El panel usa el mismo acceso que el admin de Django: contraseña, segundo
factor obligatorio (D-034) y contraseña propia tras la temporal (D-041). Los
4 administradores pueden hacer todo (D-058).
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.conf import settings
from django.contrib import admin
from django.contrib.auth.models import User
from django.http import Http404, HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers

from asistencia.seguridad import cuentas
from asistencia.seguridad.sitio import DESPUES_DE_ENTRAR, verificado

RUTA = "/panel/"

_CABECERAS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "Permissions-Policy": (
        "geolocation=(), camera=(), microphone=(), display-capture=(), clipboard-read=(), "
        "payment=(), usb=(), serial=(), hid=(), midi=(), publickey-credentials-get=()"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
}


def solo_administradores(vista: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """Deja pasar solo a administradores con el segundo factor ya verificado."""

    @wraps(vista)
    def envoltura(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if admin.site.has_permission(request):
            return vista(request, *args, **kwargs)
        usuario = request.user
        if not isinstance(usuario, User) or not (usuario.is_active and usuario.is_staff):
            # 404 y sin tocar la sesión: no revela la ruta del admin, que no
            # debe ser obvia, ni crea una sesión por visita.
            raise Http404
        # Al terminar de entrar, el administrador vuelve a la primera página del
        # panel que pidió. Se guarda una sola vez: escribir la sesión en cada
        # visita alargaría una sesión que aún no tiene el segundo factor.
        if DESPUES_DE_ENTRAR not in request.session:
            request.session[DESPUES_DE_ENTRAR] = request.get_full_path()
        if cuentas.temporal_pendiente(usuario):
            return redirect("admin:contrasena_propia")
        if not verificado(request):
            return redirect("admin:segundo_factor")
        return redirect("admin:login")

    return envoltura


class PanelMiddleware:
    """Cabeceras estrictas y sin caché en el panel y en el admin, incluso en un 404.

    El admin (entrar, segundo factor, contraseña) lleva las mismas: no tiene
    scripts ni estilos dentro de la página.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        respuesta = self.get_response(request)
        if request.path_info.startswith((RUTA, f"/{settings.ADMIN_RUTA}")):
            add_never_cache_headers(respuesta)
            for nombre, valor in _CABECERAS.items():
                respuesta[nombre] = valor
        return respuesta
