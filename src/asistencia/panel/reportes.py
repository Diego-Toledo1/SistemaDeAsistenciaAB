"""Reportes: elegir empresa, lugar y periodo, ver la vista previa (9a) y
verificarlo antes de exportar (9b, P-007).

Todo lo que llega del navegador se valida aquí; lo que no es válido se ignora y
se avisa. Lo que decide si se puede exportar está en ``reportes.verificacion``:
el navegador solo ayuda (cuenta los segundos y avisa que llegó al final).
Exportar va en la 9c.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse, QueryDict
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from asistencia.catalogos.models import Ciudad, Empresa, Servicio, Zona
from asistencia.comun.ip import ip_cliente
from asistencia.dominio.periodos import TipoPeriodo, periodo_de
from asistencia.panel import consultas as q
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.views import _pagina, _url
from asistencia.reportes import contenido as c
from asistencia.reportes import contrasenas
from asistencia.reportes import exportacion as ex
from asistencia.reportes import verificacion as ver
from asistencia.reportes.models import VerificacionReporte

_LUGAR = re.compile(r"\A(zona|ciudad|servicio)-([1-9][0-9]{0,8})\Z")
_ID = re.compile(r"\A[1-9][0-9]{0,8}\Z")


@dataclass(frozen=True, slots=True)
class Pedido:
    empresa: str = ""
    lugar: str = ""
    periodo: str = ""
    fecha: str = ""


def _opciones_lugar() -> list[tuple[str, list[tuple[str, str]]]]:
    """Grupos de la lista "Lugar": zonas, ciudades y servicios."""
    return [
        ("Zonas", [(f"zona-{z.pk}", z.nombre) for z in Zona.objects.all()]),
        (
            "Ciudades",
            [
                (f"ciudad-{x.pk}", f"{x.nombre}, {x.zona.nombre}")
                for x in Ciudad.objects.select_related("zona")
            ],
        ),
        (
            "Servicios",
            [
                (f"servicio-{s.pk}", f"{s.nombre}, {s.ciudad.nombre}, {s.ciudad.zona.nombre}")
                for s in Servicio.objects.select_related("ciudad__zona")
            ],
        ),
    ]


@dataclass(slots=True)
class Lectura:
    """Lo que se entendió de lo que pidió el navegador."""

    pedido: Pedido
    empresa: Empresa | None
    alcance: c.Alcance | None
    tipo: TipoPeriodo | None
    fecha: date
    avisos: list[str]


def _leer(datos: QueryDict, hoy: date) -> Lectura:
    ayer = hoy - timedelta(days=1)
    pedido = Pedido(
        empresa=datos.get("empresa", "")[:12],
        lugar=datos.get("lugar", "")[:24],
        periodo=datos.get("periodo", "")[:12],
        fecha=datos.get("fecha", "")[:12],
    )
    avisos: list[str] = []

    empresa = None
    if pedido.empresa:
        if _ID.match(pedido.empresa):
            empresa = Empresa.objects.filter(pk=int(pedido.empresa)).first()
        if empresa is None:
            avisos.append("La empresa elegida no existe.")
    alcance = None
    if pedido.lugar:
        m = _LUGAR.match(pedido.lugar)
        if m:
            alcance = c.alcance_de(c.Nivel(m.group(1)), int(m.group(2)))
        if alcance is None:
            avisos.append("El lugar elegido no existe.")
    tipo = None
    if pedido.periodo:
        if pedido.periodo in TipoPeriodo.__members__:
            tipo = TipoPeriodo(pedido.periodo)
        else:
            avisos.append("El periodo elegido no es válido.")
    fecha: date = ayer
    if pedido.fecha:
        leida, aviso = q.leer_fecha(pedido.fecha, hoy)
        if leida is None:
            avisos.append(aviso.replace("se muestra hoy", "se usa ayer"))
        else:
            fecha = leida
    return Lectura(pedido, empresa, alcance, tipo, fecha, avisos)


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    lectura = _leer(request.GET, hoy)
    pedido, empresa, alcance, tipo, fecha, avisos = (
        lectura.pedido,
        lectura.empresa,
        lectura.alcance,
        lectura.tipo,
        lectura.fecha,
        lectura.avisos,
    )
    reporte = None
    pidio = any((pedido.empresa, pedido.lugar, pedido.periodo))
    if empresa and alcance and tipo:
        reporte = c.armar(empresa, alcance, periodo_de(tipo, fecha), ahora)
    elif pidio and not avisos:
        avisos.append("Elige la empresa, el lugar y el periodo para ver el reporte.")

    return _pagina(
        request,
        "panel/reportes.html",
        "reportes",
        pedido=pedido,
        empresas=list(Empresa.objects.all()),
        lugares=_opciones_lugar(),
        periodos=list(c.PERIODOS.items()),
        fecha=fecha,
        maximo=hoy,
        minimo=q.PRIMERA_FECHA,
        avisos=avisos,
        minimo_segundos=ver.segundos_minimos(),
        clave_mes=contrasenas.estado(*contrasenas.mes_de(ahora)),
        mes_contrasena=ex.mes_texto(ahora),
        **_textos(reporte),
    )


def _textos(reporte: c.Reporte | None) -> dict[str, Any]:
    """Lo que la plantilla del reporte necesita además del reporte."""
    return {
        "reporte": reporte,
        "periodo_texto": c.periodo_texto(reporte.periodo) if reporte else "",
        "cubierto_texto": (
            f"del {c.fecha_completa(reporte.cubierto.desde).lower()}"
            f" al {c.fecha_completa(reporte.cubierto.hasta).lower()}"
            if reporte and reporte.cubierto
            else ""
        ),
        "nota_zona": c.NOTA_ZONA,
    }


# --- Verificación antes de exportar (9b) -------------------------------------


def _a_la_lista(v: VerificacionReporte) -> str:
    """La vista previa del mismo reporte."""
    return _url(
        "panel:reportes",
        empresa=v.empresa_id,
        lugar=f"{v.nivel}-{v.lugar_id}",
        periodo=v.periodo,
        fecha=v.desde.isoformat(),
    )


def _verificacion(request: HttpRequest, pk: uuid.UUID) -> VerificacionReporte:
    """La verificación del administrador; la de otro, como si no existiera."""
    v = (
        VerificacionReporte.objects.select_related("empresa")
        .filter(pk=pk, autor=_autor(request))
        .first()
    )
    if v is None:
        raise Http404
    return v


def _ir(v: VerificacionReporte, ancla: str = "") -> HttpResponse:
    return redirect(reverse("panel:verificacion", args=[v.pk]) + (f"#{ancla}" if ancla else ""))


def _quiere_json(request: HttpRequest) -> bool:
    return "application/json" in request.headers.get("Accept", "")


@solo_administradores
@require_POST
def verificar(request: HttpRequest) -> HttpResponse:
    """Empieza (o retoma) la verificación del reporte que se está viendo."""
    ahora = timezone.now()
    lectura = _leer(request.POST, q.hoy_panel(ahora))
    volver = _url(
        "panel:reportes",
        empresa=lectura.pedido.empresa,
        lugar=lectura.pedido.lugar,
        periodo=lectura.pedido.periodo,
        fecha=lectura.pedido.fecha,
    )
    if lectura.avisos or not (lectura.empresa and lectura.alcance and lectura.tipo):
        messages.info(
            request, "Elige la empresa, el lugar y el periodo del reporte que quieres verificar."
        )
        return redirect(volver)
    reporte = c.armar(
        lectura.empresa, lectura.alcance, periodo_de(lectura.tipo, lectura.fecha), ahora
    )
    if not reporte.personas:
        messages.info(request, "Este reporte no tiene a nadie: no hay nada que verificar.")
        return redirect(volver)
    try:
        v = ver.iniciar(_autor(request), lectura.empresa, reporte, ahora)
    except ver.VerificacionInvalida as ex:
        messages.info(request, str(ex))
        return redirect(volver)
    return _ir(v)


def _ver_confirmada(request: HttpRequest, v: VerificacionReporte) -> HttpResponse:
    alcance = c.alcance_de(c.Nivel(v.nivel), v.lugar_id)
    periodo = periodo_de(TipoPeriodo(v.periodo), v.desde)
    if v.confirmada_en is None:
        raise Http404
    return _pagina(
        request,
        "panel/verificacion_hecha.html",
        "reportes",
        v=v,
        empresa=v.empresa.nombre,
        alcance=alcance,
        periodo_texto=c.periodo_texto(periodo),
        confirmada_texto=c.momento_texto(v.confirmada_en),
        a_la_lista=_a_la_lista(v),
        formatos=list(ex.FORMATOS.items()),
        hay_llave=contrasenas.hay_llave(),
        mes_contrasena=ex.mes_texto(timezone.now()),
    )


@solo_administradores
@require_GET
def verificacion(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    ahora = timezone.now()
    v = _verificacion(request, pk)
    if v.confirmada_en is not None:
        return _ver_confirmada(request, v)
    reporte = ver.reporte_de(v, ahora)
    if reporte is None:
        messages.info(request, "El lugar de este reporte ya no existe.")
        return redirect("panel:reportes")
    try:
        cambio, inactiva = ver.abrir(v.pk, _autor(request), reporte.huella, ahora)
    except ver.YaConfirmada:  # otra pestaña la confirmó en medio
        v.refresh_from_db()
        return _ver_confirmada(request, v)
    v.refresh_from_db()
    estado = ver.estado_de(v, reporte, ahora)
    return _pagina(
        request,
        "panel/verificacion.html",
        "reportes",
        v=v,
        estado=estado,
        cambio=cambio,
        cambio_texto=ver.REPORTE_CAMBIO,
        inactiva=inactiva and not cambio,
        inactiva_texto=ver.INACTIVA,
        minimo=ver.segundos_minimos(),
        a_la_lista=_a_la_lista(v),
        **_textos(reporte),
    )


@solo_administradores
@require_POST
def marcar(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    """ "Revisada": las anomalías de una persona."""
    v = _verificacion(request, pk)
    empleado = request.POST.get("empleado", "")
    if not (empleado.isascii() and empleado.isdigit() and len(empleado) < 10):
        raise Http404
    huella = request.POST.get("huella", "")[:80]
    try:
        ver.marcar_persona(v.pk, _autor(request), int(empleado), huella, timezone.now())
    except ver.VerificacionInvalida as ex:
        if _quiere_json(request):
            return JsonResponse({"ok": False, "mensaje": str(ex)}, status=409)
        messages.info(request, str(ex))
        return _ir(v, f"p-{empleado}")
    if _quiere_json(request):
        return JsonResponse({"ok": True})
    return _ir(v, f"p-{empleado}")


@solo_administradores
@require_POST
def recorrido(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    """Llegó al final del reporte."""
    v = _verificacion(request, pk)
    huella = request.POST.get("huella", "")[:80]
    try:
        quedo = ver.marcar_recorrido(v.pk, _autor(request), huella, timezone.now())
    except ver.YaConfirmada as ex:
        quedo, mensaje = False, str(ex)
    else:
        mensaje = "" if quedo else ver.REPORTE_CAMBIO
    if _quiere_json(request):
        return JsonResponse({"ok": quedo, "mensaje": mensaje}, status=200 if quedo else 409)
    if mensaje:
        messages.info(request, mensaje)
    return _ir(v, "verificacion")


@solo_administradores
@require_http_methods(["GET", "POST"])
def confirmar(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    """ "¿Está seguro de que el formato es correcto?" Sí: queda verificado. No: vuelve."""
    ahora = timezone.now()
    v = _verificacion(request, pk)
    if v.confirmada_en is not None:
        messages.info(request, ver.YA_CONFIRMADA)
        return _ir(v)
    if request.method == "POST":
        try:
            ver.confirmar(v.pk, _autor(request), ahora, ip_cliente(request))
        except ver.VerificacionInvalida as ex:  # también si ya estaba confirmada
            messages.info(request, str(ex))
        else:
            messages.success(request, "Listo: el reporte quedó verificado.")
        return _ir(v)
    reporte = ver.reporte_de(v, ahora)
    if reporte is None:
        messages.info(request, "El lugar de este reporte ya no existe.")
        return redirect("panel:reportes")
    if reporte.huella != v.huella:
        try:
            ver.sincronizar(v.pk, _autor(request), reporte.huella, ahora)
        except ver.YaConfirmada as ex:  # otra pestaña la confirmó en medio
            messages.info(request, str(ex))
            return _ir(v)
        messages.info(request, ver.REPORTE_CAMBIO)
        return _ir(v)
    estado = ver.estado_de(v, reporte, ahora)
    if not estado.lista:
        messages.info(request, "Todavía falta: " + " ".join(estado.faltantes()))
        return _ir(v, "verificacion")
    return _pagina(
        request,
        "panel/verificacion_confirmar.html",
        "reportes",
        v=v,
        estado=estado,
        **_textos(reporte),
    )


# --- Exportar (9c) ------------------------------------------------------------


@solo_administradores
@require_POST
@sensitive_variables()
def exportar(request: HttpRequest, pk: uuid.UUID, formato: str) -> HttpResponse:
    """Descarga el reporte verificado, cifrado. POST: genera y queda en la bitácora."""
    if formato not in ex.FORMATOS:
        raise Http404
    v = _verificacion(request, pk)
    try:
        archivo = ex.exportar(v.pk, _autor(request), formato, timezone.now(), ip_cliente(request))
    except ex.NoSePuedeExportar as error:
        messages.info(request, str(error))
        return _ir(v)
    respuesta = HttpResponse(archivo.contenido, content_type=archivo.tipo)
    respuesta["Content-Disposition"] = f'attachment; filename="{archivo.nombre}"'
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


@solo_administradores
@require_POST
@sensitive_variables()
def contrasena(request: HttpRequest) -> HttpResponse:
    """Muestra la contraseña del mes (D-143). Cada vez queda en la bitácora."""
    ahora = timezone.now()
    try:
        texto = ex.mostrar_contrasena(_autor(request), ahora, ip_cliente(request))
    except ex.NoSePuedeExportar as error:
        messages.info(request, str(error))
        return redirect("panel:reportes")
    return _pagina(
        request,
        "panel/reportes_contrasena.html",
        "reportes",
        contrasena=texto,
        mes=ex.mes_texto(ahora),
    )


@sensitive_post_parameters("clave_admin")
@solo_administradores
@require_POST
@sensitive_variables()
def restablecer_contrasena(request: HttpRequest) -> HttpResponse:
    """Contraseña nueva del mes si se perdió la llave (D-145), con la del administrador."""
    ahora = timezone.now()
    try:
        reemplazo = ex.restablecer_contrasena(
            _autor(request), request.POST.get("clave_admin", ""), ahora, ip_cliente(request)
        )
    except ex.NoSePuedeExportar as error:
        messages.info(request, str(error))
        return redirect(reverse("panel:reportes") + "#contrasena")
    return _pagina(
        request,
        "panel/reportes_contrasena.html",
        "reportes",
        contrasena=reemplazo.contrasena,
        reemplazo=reemplazo,
        mes=ex.mes_texto(ahora),
    )
