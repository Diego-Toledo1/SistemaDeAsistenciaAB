from __future__ import annotations

from typing import Any
from zoneinfo import ZoneInfo

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from asistencia.panel.acceso import solo_administradores
from asistencia.panel.menu import MENU

# Solo para mostrar la fecha y hora del encabezado; los cálculos usan la zona
# de cada puesto.
_ZONA_PANEL = ZoneInfo("America/Mexico_City")


def _pagina(request: HttpRequest, plantilla: str, seccion: str, **contexto: Any) -> HttpResponse:
    ahora = timezone.now().astimezone(_ZONA_PANEL)
    return render(
        request,
        plantilla,
        {"menu": MENU, "seccion": seccion, "ahora": ahora, **contexto},
    )


@require_GET
@solo_administradores
def inicio(request: HttpRequest) -> HttpResponse:
    return _pagina(request, "panel/inicio.html", "inicio")
