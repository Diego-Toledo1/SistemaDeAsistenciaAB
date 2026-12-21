"""Mensajes (parte 6c): las dudas que el personal envía desde el celular.

Se aclaran llamando desde el número de la empresa (D-073). Aquí se listan, con
el teléfono personal para llamar, y se marcan atendidas con un comentario de
qué se resolvió (D-101). Atender no cambia ningún registro y no se deshace.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.db.models import BooleanField, ExpressionWrapper, Q, QuerySet
from django.http import Http404, HttpRequest, HttpResponse, QueryDict
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.panel import consultas as q
from asistencia.panel import empresa as empresa_panel
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.views import _pagina, _paginar, _url
from asistencia.registros.mensajes import AtencionInvalida, MensajeYaAtendido, marcar_atendido
from asistencia.registros.models import COMENTARIO_MAXIMO, AtencionMensaje, MensajeDuda

ESTADOS = {"sin_atender": "Sin atender", "atendido": "Atendido"}
# Lo único que se conserva de la lista al volver de "Marcar atendido".
_CLAVES_LISTA = (
    "estado",
    "desde",
    "hasta",
    "nombre",
    "tipo",
    "empresa",
    "zona",
    "ciudad",
    "servicio",
    "p",
)


@dataclass(frozen=True, slots=True)
class Renglon:
    mensaje: MensajeDuda
    cuando: str  # en la zona del puesto desde donde se envió
    atencion: AtencionMensaje | None


def _atencion(m: MensajeDuda) -> AtencionMensaje | None:
    # Sin atender, la relación inversa lanza una excepción en vez de dar None.
    return getattr(m, "atencion", None)


def _cuando(m: MensajeDuda) -> str:
    local = m.enviado_en.astimezone(ZoneInfo(m.zona_horaria))
    return f"{p.fecha_larga(local.date())}, {p.hora_12(local)}"


def _lista_url(datos: QueryDict) -> str:
    """La lista con sus filtros, a partir de un texto que viene del navegador:
    solo claves conocidas y valores cortos (no se redirige a otro lado)."""
    limpios = {k: v[:200] for k in _CLAVES_LISTA if (v := datos.get(k, ""))}
    return _url("panel:mensajes", **limpios)


def _periodo(datos: QueryDict, maximo: date) -> tuple[date | None, date | None, str]:
    """Desde y hasta, opcionales: sin ellos se ven todos (ninguno sin atender se esconde)."""
    desde, aviso_d = q.leer_fecha(datos.get("desde"), maximo)
    hasta, aviso_h = q.leer_fecha(datos.get("hasta"), maximo)
    avisos = []
    if aviso_d or aviso_h:
        avisos.append("Una de las fechas no se pudo usar; se ajustó el periodo.")
    if desde and hasta and desde > hasta:
        desde, hasta = hasta, desde
        avisos.append("Las fechas estaban al revés; se acomodaron.")
    return desde, hasta, " ".join(avisos)


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    maximo = q.hoy_mas_adelantado(timezone.now())
    f = q.leer_filtros(request.GET, empresa=empresa_panel.actual_id(request))
    desde, hasta, aviso = _periodo(request.GET, maximo)
    estado = request.GET.get("estado", "")
    estado = estado if estado in ESTADOS else ""

    del_filtro: QuerySet[MensajeDuda] = MensajeDuda.objects.filter(
        empleado__in=q.filtrar(q.base(), f)
    )
    if desde:
        del_filtro = del_filtro.filter(fecha_local__gte=desde)
    if hasta:
        del_filtro = del_filtro.filter(fecha_local__lte=hasta)
    # Las cuentas respetan todos los filtros salvo el de estado, que las divide.
    pendientes = del_filtro.filter(atencion__isnull=True).count()
    atendidos = del_filtro.count() - pendientes
    visibles = del_filtro
    if estado:
        visibles = visibles.filter(atencion__isnull=estado == "sin_atender")
    # Primero las sin atender; dentro de cada grupo, las más recientes.
    visibles = (
        visibles.select_related("empleado__empresa", "puesto__servicio__ciudad", "atencion__autor")
        .annotate(sin_atender=ExpressionWrapper(Q(atencion__isnull=True), BooleanField()))
        .order_by("-sin_atender", "-enviado_en", "id")
    )
    # Sin cargar la tabla entera: el paginador pide solo la página.
    pagina, resto = _paginar(request, visibles)
    return _pagina(
        request,
        "panel/mensajes.html",
        "mensajes",
        filtros=f,
        opciones=q.opciones(),
        pagina=pagina,
        resto=resto,
        renglones=[Renglon(m, _cuando(m), _atencion(m)) for m in pagina.object_list],
        pendientes=pendientes,
        atendidos=atendidos,
        desde=desde,
        hasta=hasta,
        maximo=maximo,
        aviso=aviso,
        estado=estado,
        estados=list(ESTADOS.items()),
        volver=request.GET.urlencode(),
        filtrado=bool(not f.vacios or estado or desde or hasta),
    )


def _leer_mensaje(valor: str | None) -> MensajeDuda:
    try:
        pk = uuid.UUID(str(valor)[:36])
    except ValueError:
        raise Http404 from None
    # Las tablas de solo inserción tienen un manejador sin tipos: se anota aquí.
    m: MensajeDuda | None = (
        MensajeDuda.objects.select_related(
            "empleado__empresa", "puesto__servicio__ciudad", "atencion__autor"
        )
        .filter(pk=pk, empleado__in=q.base())
        .first()
    )
    if m is None:
        raise Http404
    return m


@solo_administradores
@require_http_methods(["GET", "POST"])
def atender(request: HttpRequest) -> HttpResponse:
    datos = request.POST if request.method == "POST" else request.GET
    m = _leer_mensaje(datos.get("mensaje"))
    volver = QueryDict(datos.get("volver", "")[:2000])
    a_la_lista = _lista_url(volver)
    error, comentario = "", ""
    if request.method == "POST":
        comentario = datos.get("comentario", "")[: COMENTARIO_MAXIMO * 2]
        try:
            marcar_atendido(m.pk, comentario, _autor(request), ip_cliente(request))
        except MensajeYaAtendido as ex:  # doble envío u otro administrador
            messages.info(request, str(ex))
            return redirect(a_la_lista)
        except AtencionInvalida as ex:
            error = str(ex)
        else:
            messages.success(request, f"Mensaje de {m.empleado.nombre_completo} atendido.")
            return redirect(a_la_lista)
    contexto: dict[str, Any] = {
        "m": m,
        "cuando": _cuando(m),
        "hecha": _atencion(m),
        "error": error,
        "comentario": comentario,
        "maximo_comentario": COMENTARIO_MAXIMO,
        "volver": volver.urlencode(),
        "a_la_lista": a_la_lista,
    }
    return _pagina(request, "panel/atender_mensaje.html", "mensajes", **contexto)
