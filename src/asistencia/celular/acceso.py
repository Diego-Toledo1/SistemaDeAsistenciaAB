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
from django.shortcuts import redirect, render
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


def _suspendido(
    request: HttpRequest, vista: Callable[..., HttpResponseBase]
) -> HttpResponseBase | None:
    """Celular suspendido (D-127): aviso fijo y nada más. La instalación y las
    páginas "Sin conexión" siguen; la activación también muestra el aviso, para
    no gastar un código en un celular que solo hay que reactivar."""
    ruta = request.resolver_match
    if getattr(vista, "sin_celular", False) and not (ruta and ruta.url_name == "activar"):
        return None
    if ruta and "api" in ruta.namespaces:
        # Checar y enviar duda llegan a su servicio: un reintento de lo que ya se
        # guardó antes de suspenderlo se confirma; lo nuevo se rechaza ahí mismo.
        if ruta.url_name in _CON_REINTENTO:
            return None
        return JsonResponse({"error": "suspendido"}, status=423)
    respuesta = render(request, "celular/suspendido.html", status=403)
    # Se renueva como en el inicio: una suspensión larga no deja vencer la cookie,
    # y al reactivarlo vuelve a funcionar sin código nuevo.
    poner_cookie(respuesta, request.COOKIES[COOKIE_CELULAR])
    return respuesta


_CON_REINTENTO = frozenset({"checar", "duda"})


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
        if celular is not None and celular.suspendido:
            return _suspendido(request, vista)
        if celular is not None or getattr(vista, "sin_celular", False):
            return None
        if request.resolver_match and "api" in request.resolver_match.namespaces:
            return JsonResponse({"error": "no_autorizado"}, status=401)
        return redirect("celular:activar")
