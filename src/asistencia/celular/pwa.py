"""Instalación como aplicación y página "Sin conexión" (D-055).

Son públicas a propósito: el navegador las pide sin la cookie del celular y no
contienen datos de nadie.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_GET

from asistencia.celular.acceso import sin_celular

_AQUI = Path(__file__).parent
_ARCHIVOS = ("celular.css", "sin-conexion.js")
_PLANTILLAS = ("base.html", "sin_conexion.html")


@lru_cache(maxsize=1)
def version() -> str:
    """Cambia cuando cambia algo de lo que el celular guarda, incluidos los textos de aquí."""
    resumen = hashlib.sha256()
    for nombre in _ARCHIVOS:
        resumen.update((_AQUI / "static/celular" / nombre).read_bytes())
    for nombre in _PLANTILLAS:
        resumen.update((_AQUI / "templates/celular" / nombre).read_bytes())
    resumen.update((_AQUI / "pwa.py").read_bytes())
    return resumen.hexdigest()[:12]


@sin_celular
@require_GET
def manifiesto(request: HttpRequest) -> HttpResponse:
    inicio = reverse("celular:inicio")
    iconos = [
        {
            "src": static(f"celular/icono-{lado}.png"),
            "sizes": f"{lado}x{lado}",
            "type": "image/png",
            "purpose": proposito,
        }
        for lado in (192, 512)
        for proposito in ("any", "maskable")
    ]
    datos = {
        "id": inicio,
        "name": "Registro de asistencia y salida",
        "short_name": "Asistencia A&B",
        "description": "Servicios de Seguridad Privada y Limpieza",
        "lang": "es-MX",
        "start_url": inicio,
        "scope": inicio,
        "display": "standalone",
        "theme_color": "#141112",
        "background_color": "#141112",
        "icons": iconos,
    }
    return JsonResponse(datos, content_type="application/manifest+json")


@sin_celular
@require_GET
def trabajador(request: HttpRequest) -> HttpResponse:
    contexto = {
        "version": version(),
        "archivos": [static(f"celular/{nombre}") for nombre in _ARCHIVOS],
    }
    return render(request, "celular/sw.js", contexto, content_type="text/javascript")


@sin_celular
@require_GET
def sin_conexion(request: HttpRequest) -> HttpResponse:
    contexto = {
        "titulo": "Sin conexión",
        "consejo": "Acércate a donde haya señal y oprime el botón.",
    }
    return render(request, "celular/sin_conexion.html", contexto)


@sin_celular
@require_GET
def no_disponible(request: HttpRequest) -> HttpResponse:
    """Para cuando el servidor o el proxy contestan con un error."""
    contexto = {
        "titulo": "El sistema no está disponible",
        "consejo": "Espera unos minutos. Si sigue igual, avisa al administrador.",
    }
    return render(request, "celular/sin_conexion.html", contexto)
