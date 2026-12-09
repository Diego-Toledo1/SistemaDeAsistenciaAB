"""Administradores (D-107, D-132): lista y desactivar, con el código de la app de
quien lo hace. Crear, restablecer contraseña y reactivar siguen por comando.

Las reglas están en ``seguridad.administradores``. Todo cambio va por POST con CSRF.
"""

from __future__ import annotations

from datetime import timedelta

from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.panel import consultas as q
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.bitacora import DIAS_POR_OMISION
from asistencia.panel.formularios import _Motivo
from asistencia.panel.personal import _error
from asistencia.panel.views import _pagina, _url
from asistencia.personal.empleados import DatosInvalidos
from asistencia.seguridad import administradores as servicio

SECCION = "administradores"


class DesactivarForm(forms.Form):
    motivo = _Motivo(required=False)
    codigo = forms.CharField(
        label="Código de tu app",
        required=False,
        max_length=40,
        strip=True,
        widget=forms.TextInput(
            attrs={"autocomplete": "one-time-code", "inputmode": "numeric", "spellcheck": "false"}
        ),
    )


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    hoy = q.hoy_panel(timezone.now())
    desde = (hoy - timedelta(days=DIAS_POR_OMISION - 1)).isoformat()
    cuentas = servicio.administradores()
    return _pagina(
        request,
        "panel/administradores.html",
        SECCION,
        filas=[(c, _url("panel:bitacora", admin=c.usuario.pk, desde=desde)) for c in cuentas],
        activos=sum(1 for c in cuentas if c.usuario.is_active),
        yo=request.user.pk,
    )


@sensitive_post_parameters("codigo")
@solo_administradores
@require_http_methods(["GET", "POST"])
def desactivar(request: HttpRequest, pk: int) -> HttpResponse:
    actor = _autor(request)
    try:
        usuario = servicio.revisar(pk, actor)
    except DatosInvalidos as ex:
        messages.error(request, str(ex))
        return redirect(reverse("panel:administradores"))
    if not usuario.is_active:
        messages.info(request, f"La cuenta {usuario.get_username()} ya estaba desactivada.")
        return redirect(reverse("panel:administradores"))
    form = DesactivarForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            hecho = servicio.desactivar(
                pk,
                form.cleaned_data["motivo"],
                form.cleaned_data["codigo"],
                actor,
                ip_cliente(request),
            )
        except DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            nombre = usuario.get_username()
            if hecho:
                messages.success(request, f"Se desactivó la cuenta {nombre}: ya no puede entrar.")
            else:
                messages.info(request, f"La cuenta {nombre} ya estaba desactivada.")
            return redirect(reverse("panel:administradores"))
    return _pagina(
        request,
        "panel/administrador_desactivar.html",
        SECCION,
        form=form,
        cuenta=usuario,
        error=error,
    )
