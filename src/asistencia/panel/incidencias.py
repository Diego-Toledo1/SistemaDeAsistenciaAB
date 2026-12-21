"""Incidencias (parte 5c): lista de varios días con filtros y "Marcar revisada".

El sistema calcula las incidencias al leer (``registros.calculo``); aquí solo se
listan y se revisan. Revisar guarda un registro aparte con comentario y autor,
y no cambia ninguna checada (D-094).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.dominio.evaluacion import Incidencia
from asistencia.panel import consultas as q
from asistencia.panel import empresa as empresa_panel
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor, _leer_fecha_dia
from asistencia.panel.datos_incidencias import (
    DIAS_MAXIMO,
    empleados_del_periodo,
    periodo_por_omision,
    renglones,
)
from asistencia.panel.views import _pagina, _paginar, _url
from asistencia.personal.models import Empleado
from asistencia.registros.incidencias import (
    YA_NO_EXISTE,
    IncidenciaYaRevisada,
    RevisionInvalida,
    incidencias_del_dia,
    marcar_revisada,
)
from asistencia.registros.models import COMENTARIO_MAXIMO, RevisionIncidencia

REVISION = {"pendiente": "Pendiente", "revisada": "Revisada"}
# Lo único que se conserva de la lista al volver de "Marcar revisada".
_CLAVES_LISTA = (
    "desde",
    "hasta",
    "incidencia",
    "revision",
    "nombre",
    "tipo",
    "empresa",
    "zona",
    "ciudad",
    "servicio",
    "p",
)


def _rango(datos: QueryDict, hoy: date, maximo: date) -> tuple[date, date, str]:
    """Desde y hasta válidos; un aviso si se ajustaron."""
    hasta, aviso_h = q.leer_fecha(datos.get("hasta"), maximo)
    desde, aviso_d = q.leer_fecha(datos.get("desde"), maximo)
    avisos = []
    if aviso_h or aviso_d:
        avisos.append("Una de las fechas no se pudo usar; se ajustó el periodo.")
    if hasta is None and desde is not None:
        # Solo vino "desde": se respeta y el periodo corre hacia adelante.
        hasta = min(desde + timedelta(days=DIAS_MAXIMO - 1), max(hoy, desde))
    hasta = hasta or hoy
    desde = desde or periodo_por_omision(hasta)[0]
    if desde > hasta:
        desde, hasta = hasta, desde
        avisos.append("Las fechas estaban al revés; se acomodaron.")
    if (hasta - desde).days >= DIAS_MAXIMO:
        desde = hasta - timedelta(days=DIAS_MAXIMO - 1)
        avisos.append(f"Se muestran a lo más {DIAS_MAXIMO} días: desde el {p.fecha_corta(desde)}.")
    return desde, hasta, " ".join(avisos)


def _lista_url(datos: QueryDict) -> str:
    """La lista con sus filtros, a partir de un texto que viene del navegador:
    solo claves conocidas y valores cortos (no se redirige a otro lado)."""
    limpios = {k: v[:200] for k in _CLAVES_LISTA if (v := datos.get(k, ""))}
    return _url("panel:incidencias", **limpios)


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    maximo = q.hoy_mas_adelantado(ahora)
    f = q.leer_filtros(request.GET, empresa=empresa_panel.actual_id(request))
    desde, hasta, aviso = _rango(request.GET, hoy, maximo)
    incidencia = request.GET.get("incidencia", "")
    incidencia = incidencia if incidencia in p.INCIDENCIAS else ""
    revision = request.GET.get("revision", "")
    revision = revision if revision in REVISION else ""

    empleados = empleados_del_periodo(q.filtrar(q.base(), f), desde, hasta)
    de_la_incidencia = [
        r
        for r in renglones(empleados, desde, hasta, ahora)
        if not incidencia or r.incidencia == incidencia
    ]
    # Las cuentas respetan todos los filtros salvo el de revisión, que las divide.
    pendientes = sum(r.revision is None for r in de_la_incidencia)
    visibles = [
        r
        for r in de_la_incidencia
        if not revision or (r.revision is None) == (revision == "pendiente")
    ]
    visibles.sort(key=lambda r: (-r.fecha.toordinal(), r.empleado.nombre_completo, r.incidencia))
    pagina, resto = _paginar(request, visibles)
    return _pagina(
        request,
        "panel/incidencias.html",
        "incidencias",
        filtros=f,
        opciones=q.opciones(),
        pagina=pagina,
        resto=resto,
        renglones=list(pagina.object_list),
        total=len(visibles),
        pendientes=pendientes,
        revisadas=len(de_la_incidencia) - pendientes,
        desde=desde,
        hasta=hasta,
        maximo=maximo,
        aviso=aviso,
        incidencia=incidencia,
        revision=revision,
        incidencias=list(p.INCIDENCIAS.items()),
        revisiones=list(REVISION.items()),
        periodo=f"Del {p.fecha_corta(desde)} al {p.fecha_corta(hasta)}"
        if desde != hasta
        else p.fecha_larga(desde),
        volver=request.GET.urlencode(),
        filtrado=bool(
            not f.vacios
            or incidencia
            or revision
            or request.GET.get("desde")
            or request.GET.get("hasta")
        ),
    )


@solo_administradores
@require_http_methods(["GET", "POST"])
def revisar(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    datos = request.POST if request.method == "POST" else request.GET
    pk = datos.get("empleado", "")
    if not (pk.isascii() and pk.isdigit() and len(pk) < 10):
        raise Http404
    e: Empleado = get_object_or_404(q.base(), pk=int(pk))
    fecha = _leer_fecha_dia(datos.get("fecha"), q.hoy_mas_adelantado(ahora))
    incidencia = datos.get("incidencia", "")
    if incidencia not in p.INCIDENCIAS:
        raise Http404
    volver = QueryDict(datos.get("volver", "")[:2000])
    a_la_lista = _lista_url(volver)
    error, comentario = "", ""
    if request.method == "POST":
        comentario = datos.get("comentario", "")[: COMENTARIO_MAXIMO * 2]
        try:
            marcar_revisada(
                e.pk, fecha, incidencia, comentario, _autor(request), ahora, ip_cliente(request)
            )
        except IncidenciaYaRevisada as ex:  # doble envío u otro administrador
            messages.info(request, str(ex))
            return redirect(a_la_lista)
        except RevisionInvalida as ex:
            # "Ya no aparece" se explica abajo, en lugar del formulario.
            error = "" if str(ex) == YA_NO_EXISTE else str(ex)
        else:
            messages.success(
                request,
                f"Incidencia revisada: {p.INCIDENCIAS[incidencia]} de {e.nombre_completo},"
                f" {p.fecha_corta(fecha)}.",
            )
            return redirect(a_la_lista)
    hecha = RevisionIncidencia.objects.filter(
        empleado=e, fecha=fecha, incidencia=incidencia
    ).first()
    vigente = Incidencia(incidencia) in incidencias_del_dia(e.pk, fecha, ahora)
    contexto: dict[str, Any] = {
        "e": e,
        "fecha": fecha,
        "fecha_texto": p.fecha_larga(fecha),
        "incidencia": incidencia,
        "incidencia_texto": p.INCIDENCIAS[incidencia],
        "hecha": hecha,
        "vigente": vigente,
        "error": error,
        "comentario": comentario,
        "maximo_comentario": COMENTARIO_MAXIMO,
        "volver": volver.urlencode(),
        "a_la_lista": a_la_lista,
        "mes": f"{fecha:%Y-%m}",
    }
    return _pagina(request, "panel/revisar_incidencia.html", "incidencias", **contexto)
