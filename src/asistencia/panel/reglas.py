"""Reglas (D-108, D-130): la versión vigente, las programadas, el historial y una
versión nueva desde hoy o después, con confirmación y resumen de qué cambia.

Las reglas están en ``configuracion.servicios``. Todo cambio va por POST con CSRF.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.configuracion import servicios
from asistencia.configuracion.models import ORDEN_REGLAS, ConfiguracionReglas
from asistencia.panel import consultas as q
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.formularios import NUEVOS_FESTIVOS, ReglasForm
from asistencia.panel.personal import _error
from asistencia.panel.views import _pagina
from asistencia.personal.empleados import DatosInvalidos, revisar_motivo

SECCION = "reglas"
HISTORIAL = 50


def _fila(v: ConfiguracionReglas) -> list[tuple[str, str]]:
    return servicios.textos(servicios.de_version(v, v.vigente_desde))


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    hoy = q.hoy_panel(timezone.now())
    vigente = servicios.vigente_en(hoy)
    versiones = list(
        ConfiguracionReglas.objects.select_related("autor").order_by(
            *(f"-{c}" for c in ORDEN_REGLAS)
        )[:HISTORIAL]
    )
    # La que vale en cada fecha es la primera de su fecha en este orden.
    vistas: set[date] = set()
    historial = []
    for v in versiones:
        vale = v.vigente_desde not in vistas
        vistas.add(v.vigente_desde)
        historial.append({"v": v, "reemplazada": not vale, "valores": _fila(v)})
    programadas = [h for h in historial if h["v"].vigente_desde > hoy and not h["reemplazada"]]
    return _pagina(
        request,
        "panel/reglas.html",
        SECCION,
        vigente=vigente,
        valores=_fila(vigente) if vigente else [],
        programadas=list(reversed(programadas)),
        historial=historial,
        total=ConfiguracionReglas.objects.count(),
        limite=HISTORIAL,
    )


def _iniciales(desde: date) -> tuple[dict[str, Any], list[str]]:
    base = servicios.vigente_en(desde)
    if base is None:
        return {"vigente_desde": desde.isoformat()}, []
    d = servicios.de_version(base, desde)
    festivos = [f.isoformat() for f in d.festivos]
    return {
        "vigente_desde": desde.isoformat(),
        "tolerancia_entrada_min": d.tolerancia_entrada_min,
        "dias_laborales": list(d.dias_laborales),
        "duracion_comida_min": d.duracion_comida_min,
        "tolerancia_comida_min": d.tolerancia_comida_min,
        "minutos_entre_checadas": d.minutos_entre_checadas,
        "dudas_por_dia": d.dudas_por_dia,
        "festivos": festivos,
    }, festivos


def _datos(form: ReglasForm) -> servicios.DatosReglas:
    d = form.cleaned_data
    return servicios.DatosReglas(
        vigente_desde=d["vigente_desde"],
        tolerancia_entrada_min=d["tolerancia_entrada_min"],
        dias_laborales=tuple(d.get("dias_laborales") or ()),
        duracion_comida_min=d["duracion_comida_min"],
        tolerancia_comida_min=d["tolerancia_comida_min"],
        minutos_entre_checadas=d["minutos_entre_checadas"],
        dudas_por_dia=d["dudas_por_dia"],
        festivos=tuple(form.todos_los_festivos()),
    )


def _motivo(form: ReglasForm) -> None:
    try:
        revisar_motivo(form.data.get("motivo", "")[:1000])
    except DatosInvalidos as ex:
        if "motivo" not in form.errors:
            form.add_error("motivo", str(ex)[:1].lower() + str(ex)[1:])


@solo_administradores
@require_http_methods(["GET", "POST"])
def nueva(request: HttpRequest) -> HttpResponse:
    minimo = servicios.hoy_mas_adelantado()
    paso = request.POST.get("paso", "") if request.method == "POST" else ""
    inicial, existentes = _iniciales(minimo)
    if paso == "editar":  # de regreso de la confirmación: lo escrito, sin errores
        inicial = {k: request.POST.get(k, "") for k in ReglasForm.base_fields}
        for k in ("dias_laborales", "festivos"):
            inicial[k] = request.POST.getlist(k)
        # Los que se desmarcaron siguen como casilla, para poder volver a marcarlos.
        existentes = sorted({*existentes, *request.POST.getlist("festivos")})
    form = ReglasForm(
        request.POST if paso in ("revisar", "guardar") else None,
        initial=inicial,
        existentes=existentes,
    )
    error = ""
    contexto: dict[str, Any] = {
        "form": form,
        "minimo": minimo,
        "nuevos": [form[f"festivo_{i}"] for i in range(1, NUEVOS_FESTIVOS + 1)],
    }
    if paso in ("revisar", "guardar"):
        valido = form.is_valid()
        _motivo(form)
        if valido and not form.errors:
            datos = _datos(form)
            try:
                if paso == "guardar":
                    servicios.guardar(
                        datos,
                        request.POST.get("version", ""),
                        form.cleaned_data["motivo"],
                        _autor(request),
                        ip_cliente(request),
                    )
                else:
                    res = servicios.resumen(datos)
            except servicios.ReglasYaGuardadas:
                messages.info(request, "Esas reglas ya estaban guardadas.")
                return redirect(reverse("panel:reglas"))
            except DatosInvalidos as ex:
                error = _error(form, ex)
            else:
                if paso == "guardar":
                    messages.success(
                        request, f"Reglas guardadas: valen desde el {datos.vigente_desde:%d/%m/%Y}."
                    )
                    return redirect(reverse("panel:reglas"))
                return _pagina(
                    request,
                    "panel/reglas_confirmar.html",
                    SECCION,
                    **contexto,
                    datos=res.datos,
                    cambios=res.cambios,
                    hasta=res.hasta,
                    version=res.huella,
                    reemplaza=res.base is not None
                    and res.base.vigente_desde == res.datos.vigente_desde,
                    festivos_iso=[f.isoformat() for f in res.datos.festivos],
                    motivo=form.cleaned_data["motivo"],
                )
    return _pagina(request, "panel/reglas_form.html", SECCION, **contexto, error=error)
