"""Quién puede entrar a las pantallas del celular.

Denegar por defecto: toda ruta del espacio de nombres ``celular`` exige un
celular activado y no revocado, salvo las marcadas con ``@sin_celular``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseBase, JsonResponse
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers
from django.views.decorators.debug import sensitive_variables

from asistencia.dispositivos.models import Dispositivo
from asistencia.dispositivos.servicios import celular_de_token

COOKIE_CELULAR = "asistencia_celular"
_RUTA_COOKIE = "/celular/"


def sin_celular[V: Callable[..., HttpResponseBase]](vista: V) -> V:
    """Marca una vista que se puede abrir sin celular activado."""
    vista.sin_celular = True  # type: ignore[attr-defined]
    return vista


def celular_opcional(request: HttpRequest) -> Dispositivo | None:
    return getattr(request, "celular", None)


def celular_de(request: HttpRequest) -> Dispositivo:
    """El celular que hace la petición; de él sale el puesto, nunca del cliente."""
    celular = celular_opcional(request)
    if celular is None:
        raise RuntimeError("La vista necesita un celular activado.")
    return celular


@sensitive_variables()
def poner_cookie(respuesta: HttpResponse, token: str) -> None:
    respuesta.set_cookie(
        COOKIE_CELULAR,
        token,
        max_age=timedelta(days=settings.CELULAR_COOKIE_DIAS),
        path=_RUTA_COOKIE,
        secure=True,
        httponly=True,
        samesite="Strict",
    )


def renovar_cookie(request: HttpRequest, respuesta: HttpResponse) -> None:
    """Vuelve a mandar la misma cookie para que no venza mientras se use."""
    celular_de(request)
    poner_cookie(respuesta, request.COOKIES[COOKIE_CELULAR])


# Nada incrustado ni de otros sitios. De los permisos se permite la ubicación y se
# niegan los demás que esta página podría pedir (no es una lista exhaustiva).
_CABECERAS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; manifest-src 'self'; worker-src 'self'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    ),
    "Permissions-Policy": (
        "geolocation=(self), accelerometer=(), camera=(), display-capture=(), "
        "clipboard-read=(), gyroscope=(), hid=(), idle-detection=(), magnetometer=(), "
        "microphone=(), midi=(), payment=(), publickey-credentials-get=(), "
        "screen-wake-lock=(), serial=(), usb=()"
    ),
}


def _es_del_celular(request: HttpRequest) -> bool:
    ruta = request.resolver_match
    return ruta is not None and ruta.namespaces[:1] == ["celular"]


class CelularMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        respuesta = self.get_response(request)
        # También en un 404 bajo /celular/, que no llega a resolver ninguna ruta.
        if _es_del_celular(request) or request.path_info.startswith(_RUTA_COOKIE):
            add_never_cache_headers(respuesta)
            for nombre, valor in _CABECERAS.items():
                respuesta[nombre] = valor
        return respuesta

    def process_view(
        self,
        request: HttpRequest,
        vista: Callable[..., HttpResponseBase],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> HttpResponseBase | None:
        if not _es_del_celular(request):
            return None
        celular = celular_de_token(request.COOKIES.get(COOKIE_CELULAR, ""))
        request.celular = celular  # type: ignore[attr-defined]
        if celular is not None or getattr(vista, "sin_celular", False):
            return None
        if request.resolver_match and "api" in request.resolver_match.namespaces:
            return JsonResponse({"error": "no_autorizado"}, status=401)
        return redirect("celular:activar")
