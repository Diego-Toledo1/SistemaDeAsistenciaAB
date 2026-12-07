from __future__ import annotations

import logging

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.celular.acceso import (
    celular_de,
    celular_opcional,
    poner_cookie,
    renovar_cookie,
    sin_celular,
)
from asistencia.celular.forms import ActivarForm
from asistencia.comun.ip import ip_cliente
from asistencia.dispositivos import servicios
from asistencia.seguridad import limites
from asistencia.seguridad.limites import Intento

logger = logging.getLogger(__name__)

CODIGO_RECHAZADO = "El código no es válido o ya venció. Pide uno nuevo al administrador."


@require_GET
def inicio(request: HttpRequest) -> HttpResponse:
    """La página con las pantallas del empleado; lo demás lo hace celular.js."""
    contexto = {
        "puesto": celular_de(request).puesto,
        "ahora": int(timezone.now().timestamp() * 1000),
        "duda_segundos": settings.CELULAR_DUDA_SEGUNDOS,
    }
    respuesta = render(request, "celular/inicio.html", contexto)
    renovar_cookie(request, respuesta)
    return respuesta


@sin_celular
@sensitive_post_parameters("codigo")
@sensitive_variables()
@require_http_methods(["GET", "POST"])
def activar(request: HttpRequest) -> HttpResponse:
    if celular_opcional(request) is not None:
        # Ya está activado: no se gasta el código ni se deja un celular huérfano.
        return redirect("celular:inicio")
    if request.method != "POST":
        return render(request, "celular/activar.html", {"form": ActivarForm()})

    form = ActivarForm(request.POST)
    ip = ip_cliente(request)
    clave = ip or "desconocida"
    intento = limites.intentar("activacion", clave)
    if intento is Intento.BLOQUEADO:
        error = limites.mensaje_bloqueo("activacion")
        contexto = {"form": ActivarForm(con_error=True), "error": error}
        return render(request, "celular/activar.html", contexto, status=429)
    if form.is_valid():
        try:
            activado = servicios.activar(form.cleaned_data["codigo"], ip)
        except servicios.CodigoInvalido:
            pass
        else:
            limites.limpiar("activacion", clave)
            respuesta = redirect("celular:inicio")
            poner_cookie(respuesta, activado.token)
            return respuesta
    if intento is Intento.ULTIMO:
        limites.auditar_bloqueo("activacion", None, ip)
    logger.warning("Activación de celular rechazada (ip=%s)", ip)
    return render(
        request,
        "celular/activar.html",
        {"form": ActivarForm(con_error=True), "error": CODIGO_RECHAZADO},
        status=400,
    )
