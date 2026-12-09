"""Marcar, quitar y deshacer la falta de un día (parte 7c, P-019, D-121).

Se llega desde Asistencia o desde el historial de la persona. La página muestra
lo que dice el sistema de ese día y pide el motivo: es el paso de confirmación.
Las reglas están en ``registros.faltas``; todo cambio va por POST con CSRF.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse, QueryDict
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.dominio.evaluacion import AccionFalta, acciones_falta
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor, _empleado, _leer_fecha_dia
from asistencia.panel.formularios import MotivoForm
from asistencia.panel.views import _pagina, _url
from asistencia.personal.models import Empleado
from asistencia.registros.calculo import evaluar_periodo, zona_en
from asistencia.registros.faltas import (
    CAMBIO_EN_MEDIO,
    FaltaInvalida,
    FaltaYaGuardada,
    ajustar_falta,
    ajuste_vigente,
    es_futuro,
    por_que_no,
    ultimo_ajuste,
    version,
)

# Lo único que se conserva de Asistencia al volver.
_CLAVES_ASISTENCIA = (
    "nombre",
    "fecha",
    "estado",
    "incidencia",
    "tipo",
    "empresa",
    "zona",
    "ciudad",
    "servicio",
    "p",
)
_HECHO = {
    AccionFalta.MARCAR: "Falta marcada",
    AccionFalta.QUITAR: "Falta quitada",
    AccionFalta.DESHACER: "Ajuste deshecho: el día vuelve a lo que dice el sistema",
}
_EXPLICA = {
    AccionFalta.MARCAR: (
        "El día contará solo como falta, aunque tenga checadas: el retardo y la comida de"
        " ese día ya no cuentan. Las checadas no se borran."
    ),
    AccionFalta.QUITAR: (
        "El día ya no contará como falta ni en el porcentaje de asistencia. No es una falta"
        " justificada: simplemente deja de ser falta."
    ),
    AccionFalta.DESHACER: "El día vuelve a contar como lo calcula el sistema con sus checadas.",
}


def _regreso(e: Empleado, datos: QueryDict, fecha_mes: str) -> str:
    """A la lista de Asistencia con sus filtros, o al historial de la persona."""
    if datos.get("origen") == "asistencia":
        volver = QueryDict(datos.get("volver", "")[:2000])
        limpios = {k: v[:200] for k in _CLAVES_ASISTENCIA if (v := volver.get(k, ""))}
        return _url("panel:asistencia", **limpios)
    return reverse("panel:empleado", args=[e.pk]) + f"?mes={fecha_mes}"


@solo_administradores
@require_http_methods(["GET", "POST"])
def falta(request: HttpRequest, pk: int) -> HttpResponse:
    ahora = timezone.now()
    datos = request.POST if request.method == "POST" else request.GET
    e = _empleado(pk)
    fecha = _leer_fecha_dia(datos.get("fecha"), q.hoy_mas_adelantado(ahora))
    try:
        accion = AccionFalta(datos.get("accion", ""))
    except ValueError:
        raise Http404 from None
    regreso = _regreso(e, datos, f"{fecha:%Y-%m}")
    form = MotivoForm(request.POST if request.method == "POST" else None)
    error = ""
    antes = datos.get("antes", "")[:64]
    if request.method == "POST" and not form.is_valid():
        # Aunque falte el motivo, si el día cambió se avisa: el formulario se
        # vuelve a mostrar con lo que hay ahora, no con lo que se vio.
        if antes != version(ultimo_ajuste(e.pk, fecha)):
            error = CAMBIO_EN_MEDIO
    elif request.method == "POST":
        try:
            ajustar_falta(
                e.pk,
                fecha,
                accion,
                antes,
                form.cleaned_data["motivo"],
                _autor(request),
                ahora,
                ip_cliente(request),
            )
        except FaltaYaGuardada as ex:
            messages.info(request, str(ex))
            return redirect(regreso)
        except FaltaInvalida as ex:
            if ex.campo in form.fields:
                form.add_error(ex.campo, str(ex)[:1].lower() + str(ex)[1:])
            else:
                error = str(ex)
        else:
            messages.success(
                request, f"{_HECHO[accion]}: {e.nombre_completo}, {p.fecha_larga(fecha).lower()}."
            )
            return redirect(regreso)
    return _pagina(
        request,
        "panel/falta.html",
        "asistencia",
        **_contexto(e, fecha, accion, ahora),
        form=form,
        error=error,
        regreso=regreso,
        origen=datos.get("origen", "")[:20],
        volver=datos.get("volver", "")[:2000],
    )


def _contexto(e: Empleado, fecha: date, accion: AccionFalta, ahora: datetime) -> dict[str, Any]:
    """Cómo está el día ahora, con el último ajuste guardado y si se puede hacer."""
    [dia] = evaluar_periodo([e], fecha, fecha, ahora)[e.pk]
    vigente = ajuste_vigente(e.pk, fecha)
    futuro = es_futuro(e, fecha, ahora)
    posible = accion in acciones_falta(dia.resultado, vigente, futuro)
    zona = zona_en(e, fecha)
    horario = q.horarios_en({e.pk: fecha})[e.pk]
    ultimo = ultimo_ajuste(e.pk, fecha)
    return {
        "e": e,
        "fecha": fecha,
        "fecha_texto": p.fecha_larga(fecha),
        "accion": accion.value,
        "titulo": p.ACCIONES_FALTA[accion],
        "explica": _EXPLICA[accion],
        "posible": posible,
        "por_que_no": "" if posible else por_que_no(dia, accion, futuro, vigente),
        "antes": version(ultimo),
        "que_dice": dia.error or p.que_dice(dia.resultado, horario, zona, ahora),
        "jornada": dia.error or p.jornada_texto(dia.resultado, zona),
        "ultimo": ultimo if vigente is not None else None,
    }
