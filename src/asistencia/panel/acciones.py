"""Acciones del panel que guardan datos (partes 5a y 5b): vacaciones, correcciones y
registro manual.

Nada aquí edita ni borra un registro: las vacaciones se cancelan con un registro
aparte y las checadas se corrigen con una corrección aparte, con autor, motivo y
bitácora (CLAUDE.md, D-058, D-088). Todo cambio va por POST con CSRF.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, timedelta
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

from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Puesto
from asistencia.comun.ip import ip_cliente
from asistencia.dominio.evaluacion import AjusteFalta
from asistencia.dominio.identificacion import normalizar_nombre
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.tiempo import a_local
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.formularios import TIPOS, CorreccionForm, ManualForm, VacacionesForm
from asistencia.panel.views import _pagina, ficha_de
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
    hora_local,
    revisar_ajuste,
    revisar_anulacion,
    revisar_motivo,
    version_del_dia,
)
from asistencia.registros.faltas import ajuste_vigente
from asistencia.registros.manual import registrar_manual, revisar_registro
from asistencia.registros.models import AccionCorreccion, Correccion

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


AVISO_FALTA_MARCADA = (
    "Ese día tiene una falta marcada: el registro no la quita. Si sí vino, deshaz el ajuste"
    " de falta."
)


def _falta_marcada(e: Empleado, fecha: date) -> bool:
    return ajuste_vigente(e.pk, fecha) is AjusteFalta.MARCADA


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
            if not vigentes().filter(empleado=e, primer_dia=a, ultimo_dia=b).exists():
                error = str(ex)
            else:  # doble envío: ya se guardaron con el primero
                messages.info(request, "Esas vacaciones ya estaban guardadas.")
                return _volver(e, a)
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


def _nombre_zona(zona: ZoneInfo) -> str:
    return _ZONAS.get(str(zona), str(zona))


def _zona(c: ChecadaDelDia) -> str:
    return _nombre_zona(c.zona)


def _opcion(c: ChecadaDelDia) -> str:
    texto = f"{NOMBRES_TIPO[c.tipo]}{' (registro manual)' if c.manual else ''}: "
    texto += _hora(c.vigente, c.zona)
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
                # La jornada sigue: el celular no deja volver a marcar una checada
                # suya anulada; un registro manual anulado sí lo vuelve a ofrecer.
                "hoy": fecha == q.hoy_en_zona(e.puesto.zona_horaria, ahora),
                "manual": actual.manual,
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
                "manual": c.manual,
                "repetida": c.repetida and c.vigente is not None,
            }
            for c in del_dia
        ],
        form=form,
        error=error,
        resumen=resumen,
        version=version,
    )


# Registro manual (parte 5b)

_NUM = re.compile(r"núm\. ([1-9][0-9]{0,8})\)\Z")


def etiqueta(e: Empleado) -> str:
    """Cómo aparece la persona en la lista: el número evita confundir homónimos."""
    return f"{e.nombre_completo} ({e.puesto.servicio.nombre}, {e.puesto.nombre}, núm. {e.pk})"


def _elegido(texto: str) -> Empleado | None:
    """La persona elegida de la lista, o la única con ese nombre exacto."""
    texto = " ".join(texto.split())
    m = _NUM.search(texto)
    if m:
        e = q.base().filter(pk=int(m[1])).first()
        return e if e is not None and etiqueta(e) == texto else None
    iguales = list(q.base().filter(nombre_normalizado=normalizar_nombre(texto))[:2])
    return iguales[0] if len(iguales) == 1 else None


def _ya_guardado(e: Empleado, d: dict[str, Any], zonas: dict[int, str]) -> bool:
    """Doble envío: ya existe un registro manual vigente idéntico al que se envió."""
    zona = zonas.get(d["puesto"])
    if zona is None:
        return False
    try:
        instante = hora_local(d["fecha"], d["hora"], ZoneInfo(zona))
    except CorreccionInvalida:
        return False
    return (
        Correccion.objects.filter(
            empleado=e,
            accion=AccionCorreccion.AGREGAR,
            tipo=d["tipo"],
            instante_corregido=instante,
            puesto_id=d["puesto"],
        )
        .exclude(correcciones__accion=AccionCorreccion.ANULAR)
        .exists()
    )


def _texto_puesto(pu: Puesto) -> str:
    c = pu.servicio.ciudad
    return f"{pu.nombre}, {pu.servicio.nombre}, {c.nombre} ({c.zona.nombre})"


@solo_administradores
@require_http_methods(["GET", "POST"])
def manual(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    puestos = list(Puesto.objects.filter(activo=True).select_related("servicio__ciudad__zona"))
    opciones = [(pu.pk, _texto_puesto(pu)) for pu in puestos]
    opciones_zona = {pu.pk: pu.zona_horaria for pu in puestos}
    paso = request.POST.get("paso", "") if request.method == "POST" else ""
    if paso in ("revisar", "guardar"):
        form = ManualForm(request.POST, puestos=opciones)
    elif paso:
        # "Cambiar algo": vuelve con lo escrito, sin marcar errores.
        campos = ("empleado", "fecha", "tipo", "hora", "puesto", "ubicacion", "motivo")
        form = ManualForm(initial={k: request.POST.get(k, "") for k in campos}, puestos=opciones)
    else:
        inicial: dict[str, Any] = {}
        pre = (
            q.base().filter(pk=int(v)).first()
            if (v := request.GET.get("empleado", ""))
            and v.isascii()
            and v.isdigit()
            and len(v) < 10
            else None
        )
        if pre is not None:
            inicial = {
                "empleado": etiqueta(pre),
                "puesto": pre.puesto_id,
                "ubicacion": _texto_puesto(pre.puesto),
            }
        f = request.GET.get("fecha", "")
        if _FECHA.match(f):
            inicial["fecha"] = f
        form = ManualForm(initial=inicial, puestos=opciones)
    error, previa, e = "", None, None
    if paso in ("revisar", "guardar") and form.is_valid():
        d = form.cleaned_data
        e = _elegido(d["empleado"])
        if e is None:
            form.add_error("empleado", "elige a la persona de la lista.")
        else:
            vista = request.POST.get("version", "") if paso == "guardar" else None
            datos = (
                e.pk,
                d["puesto"],
                d["fecha"],
                TipoChecada(d["tipo"]),
                d["hora"],
                d["ubicacion"],
            )
            try:
                motivo = revisar_motivo(d["motivo"])
                previa = revisar_registro(*datos, ahora, version=vista)
                if paso == "guardar":
                    registrar_manual(
                        *datos, motivo, _autor(request), ahora, ip_cliente(request), version=vista
                    )
                    texto = "Registro manual guardado. Queda con tu nombre y el motivo."
                    if _falta_marcada(e, d["fecha"]):
                        texto += f" {AVISO_FALTA_MARCADA}"
                    messages.success(request, texto)
                    return _volver(e, d["fecha"])
            except CorreccionInvalida as ex:
                if paso == "guardar" and _ya_guardado(e, d, opciones_zona):
                    messages.info(request, "Ese registro manual ya estaba guardado.")
                    return _volver(e, d["fecha"])
                error, previa = str(ex), None
    resumen = None
    if previa is not None and e is not None:
        resumen = {
            "tipo": dict(TIPOS)[previa.tipo],
            "fecha": p.fecha_larga(previa.instante.astimezone(previa.zona).date()),
            "hora": f"{_hora(previa.instante, previa.zona)}, hora de {_nombre_zona(previa.zona)}",
            "puesto": _texto_puesto(previa.puesto),
            "fuera": previa.fuera_de_puesto,
            "ubicacion": previa.ubicacion,
            "motivo": revisar_motivo(form.cleaned_data["motivo"]),
            "vacaciones": previa.en_vacaciones,
            "falta_marcada": _falta_marcada(e, form.cleaned_data["fecha"]),
            "falta_url": reverse("panel:falta", args=[e.pk])
            + "?"
            + urlencode({"fecha": form.cleaned_data["fecha"].isoformat(), "accion": "deshacer"}),
            "version": previa.version,
            "ficha": [("Nombre", e.nombre_completo), *ficha_de(e, hoy)],
        }
    activos = q.base().exclude(fecha_baja__lt=hoy - timedelta(days=366)).order_by("nombre_completo")
    return _pagina(
        request,
        "panel/manual.html",
        "manual",
        form=form,
        error=error,
        resumen=resumen,
        lista=[etiqueta(x) for x in activos],
        hoy=hoy,
    )
