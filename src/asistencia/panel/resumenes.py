"""Resúmenes visuales de la semana y del mes (P-008, D-146, D-153). Solo lectura.

El panel los arma solo, sin generar ni guardar archivos. Cuentan los días que ya
cerraron en el puesto de cada quien, igual que los reportes, y se comparan con
los mismos días del periodo anterior (del 1 al 13 contra del 1 al 13) para que
un periodo en curso no se compare con uno completo.

El lugar se filtra por el puesto actual de cada persona, como en Asistencia: quien
cambió de puesto a media semana cuenta toda la semana en su puesto actual. El
reporte, en cambio, sí sigue el historial de puestos.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from asistencia.dominio.evaluacion import EstadoMomento, Incidencia
from asistencia.dominio.periodos import Periodo, TipoPeriodo, parte_cerrada, periodo_de
from asistencia.panel import consultas as q
from asistencia.panel import empresa as empresa_panel
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.views import _pagina, _url
from asistencia.personal.models import Empleado
from asistencia.registros.calculo import DiaEmpleado
from asistencia.reportes.contenido import Resumen, resumen_dia

MAX_PERSONAS = 10
MAX_SERVICIOS = 8


class Vista(StrEnum):
    SEMANA = "semana"
    MES = "mes"


_TIPO = {Vista.SEMANA: TipoPeriodo.SEMANAL, Vista.MES: TipoPeriodo.MENSUAL}


@dataclass(frozen=True, slots=True)
class Pedido:
    vista: Vista
    periodo: Periodo  # la semana o el mes completo
    aviso: str = ""


def leer_pedido(datos: Mapping[str, str], hoy: date, maximo: date) -> Pedido:
    """Vista y periodo pedidos; lo que no es válido se cambia por la semana o el mes de hoy."""
    valor = datos.get("vista", "")
    vista = Vista(valor) if valor in Vista._value2member_map_ else Vista.SEMANA
    fecha, aviso = q.leer_fecha(datos.get("fecha"), maximo)
    return Pedido(vista, periodo_de(_TIPO[vista], fecha or hoy), aviso)


def mismos_dias_antes(cubierto: Periodo) -> Periodo:
    """Los mismos días del periodo anterior: del 1 al 13 de noviembre para el 1 al 13 de
    diciembre; de lunes a miércoles de la semana pasada para lunes a miércoles."""
    anterior = periodo_de(cubierto.tipo, cubierto.desde - timedelta(days=1))
    hasta = min(anterior.hasta, anterior.desde + timedelta(days=cubierto.dias - 1))
    return Periodo(cubierto.tipo, anterior.desde, hasta)


def porcentaje(r: Resumen) -> float | None:
    """Asistencias entre los días que debían trabajar; ``None`` si no había ninguno."""
    return round(100 * r.asistencias / r.laborales, 1) if r.laborales else None


@dataclass(slots=True)
class Conteo:
    """Lo que se cuenta de un periodo: total, por día, por zona, por servicio y por persona."""

    total: Resumen = field(default_factory=Resumen)
    personas: set[int] = field(default_factory=set)
    por_dia: dict[date, Resumen] = field(default_factory=lambda: defaultdict(Resumen))
    por_zona: dict[int, Resumen] = field(default_factory=lambda: defaultdict(Resumen))
    por_servicio: dict[int, Resumen] = field(default_factory=lambda: defaultdict(Resumen))
    por_persona: dict[int, Resumen] = field(default_factory=lambda: defaultdict(Resumen))


def contar(dias: Iterable[DiaEmpleado], empleados: Mapping[int, Empleado]) -> Conteo:
    c = Conteo()
    for d in dias:
        e = empleados[d.empleado_id]
        # Fuera de su alta y su baja: no es día suyo.
        if not e.activo_en(d.fecha) or not q.cuenta(d):
            continue
        r = resumen_dia(d)
        c.total += r
        c.personas.add(e.pk)
        c.por_dia[d.fecha] += r
        c.por_zona[e.puesto.servicio.ciudad.zona_id] += r
        c.por_servicio[e.puesto.servicio_id] += r
        c.por_persona[e.pk] += r
    return c


@dataclass(frozen=True, slots=True)
class Dato:
    """Un número del periodo con su comparación contra los mismos días del anterior."""

    texto: str
    valor: str
    comparacion: str
    href: str | None = None


def _diferencia(ahora: int, antes: int) -> str:
    if ahora == antes:
        return "igual"
    n = abs(ahora - antes)
    return f"{n} {'más' if ahora > antes else 'menos'}"


def _diferencia_pct(ahora: float | None, antes: float | None) -> str:
    if ahora is None or antes is None:
        return "sin comparación"
    n = round(abs(ahora - antes), 1)
    if n == 0:
        return "igual"
    puntos = p.porcentaje_texto(n).removesuffix("%")
    return f"{puntos} {'punto' if n == 1 else 'puntos'} {'más' if ahora > antes else 'menos'}"


def datos(actual: Conteo, antes: Conteo) -> list[Dato]:
    a, b = actual.total, antes.total
    filas: list[tuple[str, int, int]] = [
        ("Días que debían trabajar", a.laborales, b.laborales),
        ("Asistencias", a.asistencias, b.asistencias),
        ("Faltas", a.faltas, b.faltas),
        ("Retardos", a.retardos, b.retardos),
        ("Salidas faltantes", a.salidas_faltantes, b.salidas_faltantes),
        ("Incidencias de comida", a.comida, b.comida),
        ("Días de vacaciones", a.vacaciones, b.vacaciones),
        ("Días sin calcular", a.sin_calcular, b.sin_calcular),
    ]
    pa, pb = porcentaje(a), porcentaje(b)
    return [
        Dato(
            "Asistencia",
            "Sin días de trabajo" if pa is None else p.porcentaje_texto(pa),
            _diferencia_pct(pa, pb),
        ),
        Dato(
            "Personas",
            str(len(actual.personas)),
            _diferencia(len(actual.personas), len(antes.personas)),
        ),
        *(Dato(t, str(x), _diferencia(x, y)) for t, x, y in filas),
    ]


def _rango_texto(per: Periodo) -> str:
    if per.desde == per.hasta:
        return p.fecha_larga(per.desde)
    if per.desde.month == per.hasta.month:
        return f"del {per.desde.day} al {per.hasta.day} de {p.MESES[per.hasta.month - 1]}"
    return f"del {p.fecha_corta(per.desde)} al {p.fecha_corta(per.hasta)}"


def titulo(per: Periodo) -> str:
    if per.tipo is TipoPeriodo.MENSUAL:
        return p.mes_texto(per.desde.year, per.desde.month).capitalize()
    return f"Semana {_rango_texto(per)}"


@solo_administradores
@require_GET
def resumenes(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    pedido = leer_pedido(request.GET, hoy, q.hoy_mas_adelantado(ahora))
    filtros = q.leer_filtros(request.GET, empresa=empresa_panel.actual_id(request))
    filtros_url = {k: v for k, v in filtros.como_query().items() if k != "nombre"}
    per = pedido.periodo
    antes_completo = periodo_de(per.tipo, per.desde - timedelta(days=1))

    lista = list(q.activos_entre(q.filtrar(q.base(), filtros), antes_completo.desde, per.hasta))
    empleados = {e.pk: e for e in lista}
    cubierto = parte_cerrada(per, q.ultimo_dia_cerrado(lista, ahora))
    actual, antes = Conteo(), Conteo()
    comparado: Periodo | None = None
    if cubierto is not None:
        comparado = mismos_dias_antes(cubierto)
        actual = contar(
            q.evaluar_periodo_lista(lista, cubierto.desde, cubierto.hasta, ahora), empleados
        )
        antes = contar(
            q.evaluar_periodo_lista(lista, comparado.desde, comparado.hasta, ahora), empleados
        )

    def aqui(**cambios: Any) -> str:
        base = {"vista": pedido.vista, "fecha": per.desde, **filtros_url}
        return _url("panel:resumenes", **{**base, **cambios})

    siguiente = per.hasta + timedelta(days=1)
    es_actual = per.desde <= hoy <= per.hasta
    dias = sorted(f for f, r in actual.por_dia.items() if r.laborales)
    lugar = {k: v for k, v in filtros_url.items() if k != "tipo"}

    def a_asistencia(f: date, **extra: Any) -> str:
        return _url("panel:asistencia", fecha=f, **filtros_url, **extra)

    zonas = {e.puesto.servicio.ciudad.zona_id: e.puesto.servicio.ciudad.zona for e in lista}
    servicios = {e.puesto.servicio_id: e.puesto.servicio for e in lista}
    con_faltas = sorted(
        ((s, r.faltas) for s, r in actual.por_servicio.items() if r.faltas),
        key=lambda x: (-x[1], servicios[x[0]].nombre),
    )[:MAX_SERVICIOS]
    revisar = sorted(
        ((empleados[k], r) for k, r in actual.por_persona.items() if r.faltas or r.retardos),
        key=lambda x: (-x[1].faltas, -x[1].retardos, x[0].nombre_completo),
    )[:MAX_PERSONAS]
    mes_ficha = f"{per.desde:%Y-%m}"

    return _pagina(
        request,
        "panel/resumenes.html",
        "resumenes",
        vista=pedido.vista,
        fecha=per.desde,
        aviso=pedido.aviso,
        titulo_periodo=titulo(per),
        cubierto=cubierto,
        cubierto_texto=_rango_texto(cubierto) if cubierto else "",
        completo=cubierto is not None and cubierto.hasta == per.hasta,
        comparado_texto=_rango_texto(comparado) if comparado else "",
        pestanas=[
            # Desde el periodo de hoy se pasa al otro periodo de hoy (la semana de hoy, no
            # la del día 1); desde uno pasado, al que contiene su primer día.
            (
                v,
                "Semana" if v is Vista.SEMANA else "Mes",
                aqui(vista=v, fecha=None if es_actual else per.desde),
                v is pedido.vista,
            )
            for v in Vista
        ],
        anterior=aqui(fecha=per.desde - timedelta(days=1)) if per.desde > q.PRIMERA_FECHA else None,
        siguiente=aqui(fecha=siguiente) if siguiente <= hoy else None,
        actual_href=_url("panel:resumenes", vista=pedido.vista, **filtros_url)
        # Solo si "siguiente" no lleva ya al periodo de hoy.
        if periodo_de(per.tipo, siguiente).hasta < hoy
        else None,
        filtros=filtros,
        hay_filtros=bool(filtros_url),
        quitar_filtros=_url("panel:resumenes", vista=pedido.vista, fecha=per.desde),
        opciones=q.opciones(),
        datos=datos(actual, antes),
        asistencia_dia=p.columnas(
            [(f, round(porcentaje(actual.por_dia[f]) or 0), a_asistencia(f)) for f in dias],
            "% de asistencia",
            tope=100,
        ),
        faltas_dia=p.columnas(
            [
                (f, actual.por_dia[f].faltas, a_asistencia(f, estado=EstadoMomento.FALTA))
                for f in dias
            ],
            "faltas",
        ),
        retardos_dia=p.columnas(
            [
                (f, actual.por_dia[f].retardos, a_asistencia(f, incidencia=Incidencia.RETARDO))
                for f in dias
            ],
            "retardos",
        ),
        por_zona=p.barras(
            [
                (
                    zonas[z].nombre,
                    porcentaje(r),
                    "presente",
                    aqui(**{**{k: None for k in lugar}, "zona": z}),
                )
                for z, r in sorted(actual.por_zona.items(), key=lambda x: zonas[x[0]].nombre)
            ],
            maximo=100,
        ),
        por_servicio=p.barras(
            [
                (
                    f"{servicios[s].nombre}, {servicios[s].ciudad.nombre}",
                    n,
                    "sin",
                    aqui(**{**{k: None for k in lugar}, "servicio": s}),
                )
                for s, n in con_faltas
            ]
        ),
        revisar=[
            {
                "empleado": e,
                "faltas": r.faltas,
                "retardos": r.retardos,
                "laborales": r.laborales,
                "href": reverse("panel:empleado", args=[e.pk]) + f"?mes={mes_ficha}",
            }
            for e, r in revisar
        ],
        max_personas=MAX_PERSONAS,
    )
