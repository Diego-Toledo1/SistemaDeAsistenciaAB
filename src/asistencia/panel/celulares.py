"""Celulares (D-127, D-128): lista, código de activación, suspender, reactivar y revocar.

Las reglas están en ``dispositivos.servicios``. El código de activación solo se
muestra en la respuesta del POST que lo genera: no va a mensajes, sesión, URL
ni bitácora.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from django import forms
from django.conf import settings
from django.contrib import messages
from django.db.models import Max, QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.catalogos.models import Puesto, Zona
from asistencia.comun.ip import ip_cliente
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import (
    Dispositivo,
    MovimientoCelular,
    TipoMovimientoCelular,
)
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.catalogos import SEP
from asistencia.panel.formularios import _Motivo
from asistencia.panel.personal import _error, _errores_crudos
from asistencia.panel.views import _pagina, _paginar
from asistencia.personal.empleados import DatosInvalidos

SECCION = "celulares"

ESTADOS = [
    ("", "En uso (activos y suspendidos)"),
    ("activos", "Activos"),
    ("suspendidos", "Suspendidos"),
    ("revocados", "Revocados"),
    ("todos", "Todos"),
]


def _entero(valor: str | None) -> int | None:
    valor = (valor or "").strip()
    return int(valor) if valor.isascii() and valor.isdigit() and len(valor) < 10 else None


def lugar(p: Puesto) -> str:
    sv = p.servicio
    return SEP.join([sv.ciudad.zona.nombre, sv.ciudad.nombre, sv.nombre, p.nombre])


def estado_texto(d: Dispositivo) -> str:
    if d.revocado:
        return "Revocado"
    if not d.puesto.activo:
        return "Puesto inactivo"
    if d.suspendido:
        return "Suspendido"
    return "Activo"


@dataclass(frozen=True, slots=True)
class Fila:
    d: Dispositivo
    lugar: str
    estado: str
    ultima: str
    activado: str
    desde: str  # de la suspensión o la revocación


def _en_su_zona(d: Dispositivo, instante: datetime | None, formato: str = "%d/%m/%Y %H:%M") -> str:
    """En la hora del puesto, como se muestran todas las horas de sus checadas.

    Ya como texto: el filtro ``date`` de la plantilla la pasaría a la hora del panel.
    """
    if instante is None:
        return ""
    return f"{timezone.localtime(instante, ZoneInfo(d.puesto.zona_horaria)):{formato}}"


def _base() -> QuerySet[Dispositivo]:
    return Dispositivo.objects.select_related("puesto__servicio__ciudad__zona").annotate(
        ultima=Max("checadas__registrada_en")
    )


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    estado = request.GET.get("estado", "")
    if estado not in dict(ESTADOS):
        estado = ""
    zona_id = _entero(request.GET.get("zona"))
    puesto = Puesto.objects.filter(pk=_entero(request.GET.get("puesto")) or 0).first()
    qs = _base()
    if estado in ("", "activos", "suspendidos"):
        qs = qs.filter(revocado_en__isnull=True)
    if estado == "activos":  # los que sí pueden registrar
        qs = qs.filter(suspendido_en__isnull=True, puesto__activo=True)
    elif estado == "suspendidos":
        qs = qs.filter(suspendido_en__isnull=False)
    elif estado == "revocados":
        qs = qs.filter(revocado_en__isnull=False)
    if zona_id is not None:
        qs = qs.filter(puesto__servicio__ciudad__zona_id=zona_id)
    if puesto is not None:
        qs = qs.filter(puesto=puesto)
    qs = qs.order_by(
        "puesto__servicio__ciudad__zona__nombre",
        "puesto__servicio__ciudad__nombre",
        "puesto__servicio__nombre",
        "puesto__nombre",
        "activado_en",
    )
    pagina, resto = _paginar(request, qs)
    filas = [
        Fila(
            d,
            lugar(d.puesto),
            estado_texto(d),
            _en_su_zona(d, getattr(d, "ultima", None)) or "Ninguna",
            _en_su_zona(d, d.activado_en, "%d/%m/%Y"),
            _en_su_zona(d, d.revocado_en or d.suspendido_en),
        )
        for d in pagina
    ]
    vigentes = Dispositivo.objects.filter(revocado_en__isnull=True)
    return _pagina(
        request,
        "panel/celulares.html",
        SECCION,
        filas=filas,
        pagina=pagina,
        resto=resto,
        estados=ESTADOS,
        estado=estado,
        zonas=Zona.objects.order_by("nombre"),
        zona_id=zona_id,
        puesto=puesto,
        puesto_lugar=lugar(puesto) if puesto else "",
        filtrado=bool(estado or zona_id or puesto),
        activos=vigentes.filter(suspendido_en__isnull=True, puesto__activo=True).count(),
        suspendidos=vigentes.filter(suspendido_en__isnull=False).count(),
        volver=request.get_full_path(),
        minutos=_minutos_codigo(),
    )


def _minutos_codigo() -> int:
    return int(settings.CELULAR_CODIGO_MINUTOS)


# --- Código de activación ------------------------------------------------------------


class _PuestoActivo(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        return lugar(obj)


class CodigoForm(forms.Form):
    puesto = _PuestoActivo(
        label="Puesto",
        queryset=Puesto.objects.none(),
        error_messages={
            "required": "elige el puesto.",
            "invalid_choice": "elige un puesto activo de la lista.",
        },
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["puesto"].queryset = (  # type: ignore[attr-defined]
            Puesto.objects.filter(activo=True)
            .select_related("servicio__ciudad__zona")
            .order_by(
                "servicio__ciudad__zona__nombre",
                "servicio__ciudad__nombre",
                "servicio__nombre",
                "nombre",
            )
        )


@solo_administradores
@sensitive_variables()
@require_http_methods(["GET", "POST"])
def codigo(request: HttpRequest) -> HttpResponse:
    """Genera el código y lo muestra en esta misma respuesta, una sola vez."""
    inicial = {"puesto": _entero(request.GET.get("puesto"))}
    form = CodigoForm(request.POST if request.method == "POST" else None, initial=inicial)
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        puesto = form.cleaned_data["puesto"]
        try:
            generado = servicios.generar_codigo(puesto, _autor(request), ip_cliente(request))
        except servicios.PuestoInactivo:
            form.add_error("puesto", "el puesto está inactivo.")
        else:
            texto = generado.codigo
            return _pagina(
                request,
                "panel/celular_codigo.html",
                SECCION,
                generado=True,
                partes=(texto[:4], texto[4:]),
                lugar=lugar(puesto),
                expira=timezone.localtime(generado.registro.expira_en),
                minutos=_minutos_codigo(),
            )
    return _pagina(
        request,
        "panel/celular_codigo.html",
        SECCION,
        form=form,
        minutos=_minutos_codigo(),
    )


# --- Suspender, reactivar y revocar --------------------------------------------------


class MotivoForm(forms.Form):
    motivo = _Motivo()


ACCIONES = {
    "suspender": (TipoMovimientoCelular.SUSPENDIDO, servicios.suspender),
    "reactivar": (TipoMovimientoCelular.REACTIVADO, servicios.reactivar),
    "revocar": (TipoMovimientoCelular.REVOCADO, servicios.revocar),
}
HECHO = {
    "suspender": "Celular suspendido",
    "reactivar": "Celular reactivado",
    "revocar": "Celular revocado",
}
YA = {
    "suspender": "Ese celular ya estaba suspendido.",
    "reactivar": "Ese celular ya estaba activo.",
    "revocar": "Ese celular ya estaba revocado.",
}


def _volver(request: HttpRequest) -> str:
    """Solo de regreso a la lista de Celulares, con sus filtros."""
    volver = request.POST.get("volver") or request.GET.get("volver") or ""
    base = reverse("panel:celulares")
    if volver.startswith(base) and "//" not in volver and "\\" not in volver:
        return volver
    return base


def _posible(d: Dispositivo, accion: str) -> bool:
    if d.revocado:
        return False
    if accion == "suspender":
        return not d.suspendido
    if accion == "reactivar":
        return d.suspendido
    return True


@solo_administradores
@require_http_methods(["GET", "POST"])
def accion(request: HttpRequest, pk: str, accion: str) -> HttpResponse:
    if accion not in ACCIONES:
        raise Http404
    d = _base().filter(pk=pk).first() if _es_uuid(pk) else None
    if d is None:
        raise Http404
    tipo, funcion = ACCIONES[accion]
    volver = _volver(request)
    form = MotivoForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        try:
            hecho = funcion(d.pk, form.cleaned_data["motivo"], _autor(request), ip_cliente(request))
        except DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            if hecho:
                messages.success(request, f"{HECHO[accion]}: {d.nombre}, {lugar(d.puesto)}.")
            else:
                messages.info(request, YA[accion])
            return redirect(volver)
    elif not _posible(d, accion):
        messages.info(request, "Ese celular está revocado." if d.revocado else YA[accion])
        return redirect(volver)
    historial = (
        MovimientoCelular.objects.filter(dispositivo=d)
        .select_related("autor")
        .order_by("-creada_en")
    )
    return _pagina(
        request,
        "panel/celular_accion.html",
        SECCION,
        d=d,
        accion=accion,
        tipo=tipo,
        lugar=lugar(d.puesto),
        estado=estado_texto(d),
        form=form,
        error=error,
        volver=volver,
        historial=historial,
        otros=Dispositivo.objects.filter(
            puesto=d.puesto,
            revocado_en__isnull=True,
            suspendido_en__isnull=True,
            puesto__activo=True,
        )
        .exclude(pk=d.pk)
        .count(),
    )


def _es_uuid(texto: str) -> bool:
    try:
        uuid.UUID(texto)
    except ValueError:
        return False
    return True
