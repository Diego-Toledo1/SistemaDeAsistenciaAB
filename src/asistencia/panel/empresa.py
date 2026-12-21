"""Empresa con la que trabaja el administrador en el panel (P-025, D-161).

Se guarda en su sesión: se conserva al cambiar de sección y termina al salir.
``None`` = todas las empresas. Es una forma de ver, como un filtro: no cambia
datos ni va a la bitácora. Guía: ``docs/Guia del sistema.md``, sección 1.1.
"""

from __future__ import annotations

import re

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from asistencia.catalogos.models import Empresa
from asistencia.panel.acceso import RUTA, solo_administradores

CLAVE_SESION = "panel_empresa"
TODAS = "todas"
_ID = re.compile(r"\A[1-9][0-9]{0,8}\Z")


def actual(request: HttpRequest) -> Empresa | None:
    """La empresa elegida, si sigue activa; si no, todas (y se olvida la elección)."""
    pk = request.session.get(CLAVE_SESION)
    if not isinstance(pk, int):
        return None
    empresa = Empresa.objects.filter(pk=pk, activa=True).first()
    if empresa is None:
        del request.session[CLAVE_SESION]
    return empresa


def actual_id(request: HttpRequest) -> int | None:
    empresa = actual(request)
    return empresa.pk if empresa else None


def _regreso(request: HttpRequest) -> str:
    """De vuelta a la pantalla del panel de donde se cambió; nunca a otro sitio."""
    destino = request.POST.get("siguiente", "")
    if (
        destino.startswith(RUTA)
        and len(destino) <= 2000
        and url_has_allowed_host_and_scheme(
            destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
    ):
        return destino
    return reverse("panel:inicio")


@solo_administradores
@require_POST
def elegir(request: HttpRequest) -> HttpResponse:
    valor = request.POST.get("empresa", "")
    if valor == TODAS:
        request.session.pop(CLAVE_SESION, None)
    elif _ID.match(valor) and Empresa.objects.filter(pk=int(valor), activa=True).exists():
        request.session[CLAVE_SESION] = int(valor)
    else:
        messages.error(request, "Esa empresa no se puede elegir. Elige una de la lista.")
    return redirect(_regreso(request))
