"""La IP de quien hace la petición.

``X-Forwarded-For`` lo puede escribir cualquiera: solo se lee si la conexión
viene de un proxy de ``PROXIES_CONFIABLES``, y de derecha a izquierda.
"""

from __future__ import annotations

from ipaddress import IPv4Address, IPv6Address, ip_address

from django.conf import settings
from django.http import HttpRequest


def _leer(texto: str) -> IPv4Address | IPv6Address:
    if "%" in texto:  # zona de IPv6: PostgreSQL no la acepta
        raise ValueError("IP con zona")
    return ip_address(texto)


def _es_proxy(ip: str) -> bool:
    return any(ip_address(ip) in red for red in settings.PROXIES_CONFIABLES)


def ip_cliente(request: HttpRequest) -> str | None:
    try:
        actual = str(_leer(request.META.get("REMOTE_ADDR", "")))
    except ValueError:
        return None
    cadena = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")
    while cadena and _es_proxy(actual):
        try:
            actual = str(_leer(cadena.pop().strip()))
        except ValueError:
            break
    return actual
