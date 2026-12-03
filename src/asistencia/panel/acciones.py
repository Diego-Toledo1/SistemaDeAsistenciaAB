"""Acciones del panel que guardan datos (parte 5a): vacaciones y correcciones.

Nada aquí edita ni borra un registro: las vacaciones se cancelan con un registro
aparte y las checadas se corrigen con una corrección aparte, con autor, motivo y
bitácora (CLAUDE.md, D-058, D-088). Todo cambio va por POST con CSRF.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth.models import User
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from asistencia.catalogos.models import ZONAS_HORARIAS_MX
from asistencia.comun.ip import ip_cliente
from asistencia.dominio.tiempo import a_local
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.formularios import CorreccionForm, VacacionesForm
from asistencia.panel.views import _pagina
from asistencia.personal.models import Empleado, Vacaciones
from asistencia.personal.servicios import (
    VacacionesInvalidas,
    VacacionesYaCanceladas,
    cancelar_vacaciones,
    registrar_vacaciones,
    vigentes,
)
from asistencia.registros.correcciones import (
    ChecadaDelDia,
    CorreccionInvalida,
    ajustar_hora,
    anular,
    checadas_del_dia,
    revisar_ajuste,
    revisar_anulacion,
    revisar_motivo,
    version_del_dia,
)
from asistencia.registros.models import AccionCorreccion

_FECHA = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")
NOMBRES_TIPO = {
    "ENTRADA": "Entrada",
    "SALIDA_COMIDA": "Salida a comer",
    "REGRESO_COMIDA": "Regreso de comer",
    "SALIDA": "Salida",
}


def _autor(request: HttpRequest) -> User:
    usuario = request.user
    if not isinstance(usuario, User):  # solo_administradores ya lo exige
        raise Http404
    return usuario


def _volver(e: Empleado, fecha: date | None = None) -> HttpResponse:
    url = reverse("panel:empleado", args=[e.pk])
    if fecha is not None:
        url += "?" + urlencode({"mes": f"{fecha:%Y-%m}"})
    return redirect(url)


def _empleado(pk: int) -> Empleado:
    return get_object_or_404(q.base(), pk=pk)


# Vacaciones


@solo_administradores
@require_http_methods(["GET", "POST"])
def vacaciones(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    form = VacacionesForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and form.is_valid():
        a, b = form.cleaned_data["primer_dia"], form.cleaned_data["ultimo_dia"]
        try:
            registrar_vacaciones(e.pk, a, b, _autor(request), ip_cliente(request))
        except VacacionesInvalidas as ex:
            error = str(ex)
        else:
            messages.success(
                request, f"Vacaciones guardadas: del {p.fecha_corta(a)} al {p.fecha_corta(b)}."
            )
            return _volver(e, a)
    return _pagina(request, "panel/vacaciones.html", "empleados", e=e, form=form, error=error)


@solo_administradores
@require_http_methods(["GET", "POST"])
def cancelar(request: HttpRequest, pk: int, vid: uuid.UUID) -> HttpResponse:
    e = _empleado(pk)
    v: Vacaciones = get_object_or_404(vigentes(), pk=vid, empleado=e)
    if request.method == "POST":
        try:
            cancelar_vacaciones(v.pk, _autor(request), ip_cliente(request))
        except VacacionesYaCanceladas:
            messages.info(request, "Esas vacaciones ya estaban canceladas.")
        else:
            messages.success(
                request,
                f"Vacaciones canceladas: del {p.fecha_corta(v.primer_dia)}"
                f" al {p.fecha_corta(v.ultimo_dia)}.",
            )
        return _volver(e, v.primer_dia)
    return _pagina(request, "panel/cancelar_vacaciones.html", "empleados", e=e, v=v)


# Correcciones


def _hora(instante: Any, zona: ZoneInfo) -> str:
    return p.hora_12(a_local(instante, zona))


_ZONAS = dict(ZONAS_HORARIAS_MX)


def _zona(c: ChecadaDelDia) -> str:
    return _ZONAS.get(str(c.zona), str(c.zona))


def _opcion(c: ChecadaDelDia) -> str:
    texto = f"{NOMBRES_TIPO[c.tipo]}: {_hora(c.vigente, c.zona)}"
    if c.corregida:
        texto += f" (corregida; original {_hora(c.original, c.zona)})"
    return f"{texto}, hora de {_zona(c)}"


def _leer_fecha_dia(valor: str | None, maximo: date) -> date:
    if not valor or not _FECHA.match(valor):
        raise Http404
    try:
        f = date.fromisoformat(valor)
    except ValueError:
        raise Http404 from None
    if not (q.PRIMERA_FECHA <= f <= maximo):
        raise Http404
    return f


@solo_administradores
@require_http_methods(["GET", "POST"])
def corregir(request: HttpRequest, pk: int) -> HttpResponse:
    ahora = timezone.now()
    e = _empleado(pk)
    fecha = _leer_fecha_dia(request.GET.get("fecha"), q.hoy_mas_adelantado(ahora))
    del_dia = checadas_del_dia(e, fecha)
    vigentes_ = [c for c in del_dia if c.vigente is not None]
    opciones = [(str(c.id), _opcion(c)) for c in vigentes_]
    paso = request.POST.get("paso", "") if request.method == "POST" else ""
    if paso in ("revisar", "guardar"):
        form = CorreccionForm(request.POST, checadas=opciones)
    else:
        # "Cambiar algo" vuelve al formulario con lo escrito, sin marcar errores.
        campos = ("checada", "accion", "hora", "motivo")
        form = CorreccionForm(
            initial={k: request.POST.get(k, "") for k in campos} if paso else None,
            checadas=opciones,
        )
    error, resumen = "", None
    version = version_del_dia(del_dia)
    if paso in ("revisar", "guardar") and form.is_valid():
        d = form.cleaned_data
        cid = uuid.UUID(d["checada"])
        # Al guardar, debe valer lo mismo que se confirmó (ni otra corrección
        # en medio ni un doble envío).
        vista = request.POST.get("version", "") if paso == "guardar" else None
        try:
            motivo = revisar_motivo(d["motivo"])
            if d["accion"] == AccionCorreccion.AJUSTAR_HORA:
                actual, nueva = revisar_ajuste(e.pk, cid, d["hora"], ahora, version=vista)
                cambio = f"Ajustar la hora a {_hora(nueva, actual.zona)}, hora de {_zona(actual)}"
            else:
                actual = revisar_anulacion(e.pk, cid, version=vista)
                cambio = "Anular"
            if paso == "guardar":
                autor, ip = _autor(request), ip_cliente(request)
                if d["accion"] == AccionCorreccion.AJUSTAR_HORA:
                    ajustar_hora(e.pk, cid, d["hora"], motivo, autor, ahora, ip, version=vista)
                else:
                    anular(e.pk, cid, motivo, autor, ip, version=vista)
                messages.success(request, "Corrección guardada. La checada original se conserva.")
                return _volver(e, fecha)
            resumen = {
                "checada": _opcion(actual),
                "cambio": cambio,
                "motivo": motivo,
                "anular": d["accion"] == AccionCorreccion.ANULAR,
                # La jornada sigue: el celular no deja volver a marcar ese tipo hoy.
                "hoy": fecha == q.hoy_en_zona(e.puesto.zona_horaria, ahora),
            }
        except CorreccionInvalida as ex:
            error = str(ex)
    return _pagina(
        request,
        "panel/corregir.html",
        "empleados",
        e=e,
        fecha=fecha,
        fecha_texto=p.fecha_larga(fecha),
        del_dia=[
            {
                "tipo": NOMBRES_TIPO[c.tipo],
                "original": _hora(c.original, c.zona),
                "vigente": "Anulada" if c.vigente is None else _hora(c.vigente, c.zona),
                "corregida": c.corregida,
                "zona": _zona(c),
            }
            for c in del_dia
        ],
        form=form,
        error=error,
        resumen=resumen,
        version=version,
    )
