"""Rutas reales más una vista JSON y una de página dentro del espacio ``celular``."""

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import URLPattern, URLResolver, include, path

from asistencia.celular.acceso import celular_de
from asistencia.celular.urls import urlpatterns as urls_celular
from config.urls import urlpatterns as urls_reales


def quien(request: HttpRequest) -> HttpResponse:
    return JsonResponse({"celular": str(celular_de(request).pk)})


_api: tuple[list[URLPattern | URLResolver], str] = ([path("quien/", quien, name="quien")], "api")
_rutas: list[URLPattern | URLResolver] = [
    *urls_celular,
    path("api/", include(_api)),
    path("otra/", quien),
]
_celular = (_rutas, "celular")

_sin_celular = [u for u in urls_reales if str(u.pattern) != "celular/"]
urlpatterns = [path("celular/", include(_celular)), *_sin_celular]
