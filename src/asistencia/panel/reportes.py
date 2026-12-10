"""Reportes (parte 9a): elegir empresa, lugar y periodo, y ver la vista previa.

Solo lectura. Todo lo que llega del navegador se valida aquí; lo que no es
válido se ignora y se avisa. Exportar va en la 9c, después de la verificación
obligatoria (9b).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from django.http import HttpRequest, HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from asistencia.catalogos.models import Ciudad, Empresa, Servicio, Zona
from asistencia.dominio.periodos import TipoPeriodo, periodo_de
from asistencia.panel import consultas as q
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.views import _pagina
from asistencia.reportes import contenido as c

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


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    ayer = hoy - timedelta(days=1)
    datos = request.GET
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
        reporte=reporte,
        periodo_texto=c.periodo_texto(reporte.periodo) if reporte else "",
        cubierto_texto=(
            f"del {c.fecha_completa(reporte.cubierto.desde).lower()}"
            f" al {c.fecha_completa(reporte.cubierto.hasta).lower()}"
            if reporte and reporte.cubierto
            else ""
        ),
        nota_zona=c.NOTA_ZONA,
    )
