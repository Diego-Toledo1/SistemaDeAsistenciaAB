"""Pantallas de consulta del panel (partes 3 y 4). Nada aquí cambia datos: ver ``acciones``."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.core.paginator import Page, Paginator
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from asistencia.catalogos.models import Empresa
from asistencia.dominio.evaluacion import (
    AjusteFalta,
    EstadoMomento,
    Horario,
    Incidencia,
    ResultadoDia,
    SituacionDia,
    acciones_falta,
    porcentaje_asistencia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.tiempo import fecha_local
from asistencia.panel import consultas as q
from asistencia.panel import empresa as empresa_panel
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.datos_incidencias import (
    DIAS_POR_OMISION,
    empleados_del_periodo,
    periodo_por_omision,
    renglones,
)
from asistencia.panel.menu import MENU
from asistencia.personal.models import (
    AJUSTES_FALTA,
    Empleado,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.personal.servicios import vigentes as vacaciones_vigentes
from asistencia.registros.calculo import SIN_HORARIO, DiaEmpleado, ajustes_de_falta, hoy_en
from asistencia.registros.models import AccionCorreccion, Checada, Correccion, MensajeDuda

POR_PAGINA = 25
# Días hacia atrás que lee el Inicio para sus gráficas (14 laborales).
DIAS_HISTORIAL = 20
DIAS_GRAFICA = 14
DIAS_SEMANA = 6
_ZONA_PANEL = ZoneInfo(q.ZONA_PANEL)
# Incidencias de la gráfica del Inicio (la falta va en su propia gráfica).
_INCIDENCIAS_INICIO = [i for i in Incidencia if i is not Incidencia.FALTA]


def _pagina(request: HttpRequest, plantilla: str, seccion: str, **contexto: Any) -> HttpResponse:
    ahora = timezone.now().astimezone(_ZONA_PANEL)
    empresa = empresa_panel.actual(request)
    return render(
        request,
        plantilla,
        {
            "menu": MENU,
            "seccion": seccion,
            # Selector de empresa de la barra de arriba (D-161).
            "empresa_panel": empresa,
            "empresas_panel": list(Empresa.objects.filter(activa=True)),
            "empresa_todas": empresa_panel.TODAS,
            "ahora": ahora,
            "ahora_texto": f"{p.fecha_larga(ahora.date())}, {p.hora_12(ahora)}",
            **contexto,
            # En el menú de cada página (D-101); el Inicio ya la trae.
            "mensajes_sin_atender": contexto["mensajes_sin_atender"]
            if "mensajes_sin_atender" in contexto
            else mensajes_sin_atender(empresa.pk if empresa else None),
        },
    )


_ETIQUETAS_CAMPO = {
    "nombre_completo": "nombre",
    "tipo": "tipo",
    "telefono": "teléfono",
    "fecha_nacimiento": "nacimiento",
    "genero": "género",
}


def _movimientos(e: Empleado) -> list[tuple[MovimientoEmpleado, str]]:
    """Historial de la persona, con los campos cambiados en palabras.

    Los ajustes de falta llevan su propio límite: muchos no deben esconder el
    alta, la baja o un cambio de puesto.
    """
    qs = MovimientoEmpleado.objects.filter(empleado=e).select_related("autor")
    lista = [
        *qs.exclude(tipo__in=AJUSTES_FALTA).order_by("-creada_en")[:50],
        *qs.filter(tipo__in=AJUSTES_FALTA).order_by("-creada_en")[:50],
    ]
    lista.sort(key=lambda m: m.creada_en, reverse=True)
    return [(m, ", ".join(_ETIQUETAS_CAMPO.get(c, c) for c in m.campos)) for m in lista]


# "Cambios recientes" del Inicio (D-115): lo que cambia quién trabaja y dónde.
DIAS_CAMBIOS = 7
MAX_CAMBIOS = 12
TIPOS_CAMBIO = (
    TipoMovimiento.ALTA,
    TipoMovimiento.BAJA,
    TipoMovimiento.BAJA_DESHECHA,
    TipoMovimiento.CAMBIO_PUESTO,
    TipoMovimiento.CAMBIO_HORARIO,
    TipoMovimiento.CAMBIO_INGRESO,
)


def cambios_recientes(
    ahora: datetime, tipos: Sequence[str] = TIPOS_CAMBIO, empresa: int | None = None
) -> tuple[list[MovimientoEmpleado], int]:
    """Los más recientes de ``tipos`` y cuántos hubo en esos días.

    Quién trabaja y dónde (``TIPOS_CAMBIO``) y los ajustes de falta se piden por
    separado: muchos ajustes no deben esconder un alta o una baja.
    """
    qs = MovimientoEmpleado.objects.filter(
        tipo__in=tipos, creada_en__gte=ahora - timedelta(days=DIAS_CAMBIOS)
    )
    if empresa:
        qs = qs.filter(empleado__empresa_id=empresa)
    lista = list(qs.select_related("empleado", "autor").order_by("-creada_en")[:MAX_CAMBIOS])
    return lista, qs.count() if len(lista) == MAX_CAMBIOS else len(lista)


def mensajes_sin_atender(empresa: int | None = None) -> int:
    """La misma cuenta que la lista de Mensajes sin filtros, de la empresa elegida."""
    qs = MensajeDuda.objects.filter(atencion__isnull=True)
    if empresa:
        qs = qs.filter(empleado__empresa_id=empresa)
    return qs.count()


def _url(ruta: str, /, **params: Any) -> str:
    limpios = {k: str(v) for k, v in params.items() if v not in ("", None)}
    return reverse(ruta) + (f"?{urlencode(limpios)}" if limpios else "")


def _paginar(request: HttpRequest, lista: Sequence[Any] | QuerySet[Any]) -> tuple[Page[Any], str]:
    """Página pedida (si no es válida, la más cercana) y la query sin ``p``."""
    pagina = Paginator(lista, POR_PAGINA).get_page(request.GET.get("p"))
    resto = urlencode([(k, v) for k, v in request.GET.items() if k != "p"])
    return pagina, resto


@dataclass(frozen=True, slots=True)
class Segmento:
    """Un estado en "Personal en este momento": su cuenta y su parte de la tira."""

    valor: str
    texto: str
    color: str
    n: int
    href: str
    x: float = 0
    ancho: float = 0


@dataclass(frozen=True, slots=True)
class Fila:
    """Un empleado en un día, listo para la tabla."""

    empleado: Empleado
    estado: str
    estado_texto: str
    color: str
    incidencias: list[str]
    entrada: p.Marca | None
    comida: str
    comida_corregida: bool
    salida: p.Marca | None
    falta_texto: str
    entrada_falta: str
    tramos: list[p.Tramo]
    jornada_texto: str
    error: str | None
    fecha_texto: str = ""
    horario: str = ""
    fecha_iso: str = ""
    # Asistencia y el historial de la persona (P-019).
    que_dice: str = ""
    dia_iso: str = ""
    acciones: tuple[tuple[str, str], ...] = ()
    registrable: bool = False
    # El día no se pudo calcular por falta de horario: se ofrece asignarlo (D-088).
    sin_horario: bool = False


def _fila(
    e: Empleado,
    d: DiaEmpleado,
    horario: Horario | None,
    ahora: datetime,
    *,
    con_fecha: bool = False,
) -> Fila:
    zona = ZoneInfo(e.puesto.zona_horaria)
    r = d.resultado
    valor = q.valor_estado(d)
    texto, color = p.estado(valor)
    if valor == EstadoMomento.NO_APLICA:
        texto = "Aún no ingresa" if d.fecha < e.fecha_alta else "Baja"
    m = p.marcas(r, zona)
    comer, volver = m.get(TipoChecada.SALIDA_COMIDA), m.get(TipoChecada.REGRESO_COMIDA)
    if comer is None:
        comida = p.sin_marca(r)
    else:
        comida = comer.texto + (f" a {volver.texto}" if volver else "")
    return Fila(
        empleado=e,
        estado=valor,
        estado_texto=texto,
        color=color,
        incidencias=p.incidencias_texto(r),
        entrada=m.get(TipoChecada.ENTRADA),
        comida=comida,
        comida_corregida=bool(
            (comer and comer.corregida) or (volver is not None and volver.corregida)
        ),
        salida=m.get(TipoChecada.SALIDA),
        falta_texto=p.sin_marca(r),
        entrada_falta=p.sin_marca(r, TipoChecada.ENTRADA),
        tramos=p.jornada(r, zona, horario, ahora),
        jornada_texto=p.jornada_texto(r, zona) if d.error is None else d.error,
        error=d.error,
        fecha_texto=p.fecha_larga(d.fecha) if con_fecha else "",
        fecha_iso=d.fecha.isoformat() if con_fecha else "",
        horario=p.horario_texto(horario) if horario else "Sin horario",
        que_dice=d.error or p.que_dice(r, horario, zona, ahora),
        dia_iso=d.fecha.isoformat(),
    )


def _con_acciones(f: Fila, d: DiaEmpleado, vigente: AjusteFalta | None, ahora: datetime) -> Fila:
    """Lo que se puede hacer ese día desde la lista: registro manual y la falta."""
    e = f.empleado
    hoy = hoy_en(e.puesto.zona_horaria, ahora)
    futuro = d.fecha > hoy
    acciones = acciones_falta(d.resultado, vigente, futuro)
    return replace(
        f,
        sin_horario=d.error == SIN_HORARIO,
        acciones=tuple((a.value, p.ACCIONES_FALTA[a]) for a in acciones),
        registrable=e.fecha_alta <= d.fecha <= hoy
        and (e.fecha_baja is None or d.fecha <= e.fecha_baja),
    )


def _resultados(dias: list[DiaEmpleado]) -> list[ResultadoDia]:
    return [d.resultado for d in dias if d.resultado is not None]


@solo_administradores
@require_GET
def inicio(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    empresa = empresa_panel.actual_id(request)
    # Solo la empresa del selector de arriba (D-161); sin elegir, todas.
    base = q.base().filter(empresa_id=empresa) if empresa else q.base()
    # Un día de margen a cada lado: el día de cada puesto puede no ser el del centro.
    empleados = list(
        q.activos_entre(base, hoy - timedelta(days=DIAS_HISTORIAL + 1), hoy + timedelta(days=1))
    )
    por_id = {e.pk: e for e in empleados}

    dias_hoy = [d for d in q.evaluar_hoy(empleados, ahora).values() if q.cuenta(d)]
    conteo = Counter(q.valor_estado(d) for d in dias_hoy)
    total = len(dias_hoy)
    estados = [
        Segmento(v, *p.estado(v), conteo[v], _url("panel:asistencia", estado=v))
        for v in p.ORDEN_HOY
        if conteo[v] or v not in (EstadoMomento.DESCANSO, EstadoMomento.FALTA, p.ERROR)
    ]
    tira, x = [], 0.0
    for s in estados:
        if s.n:
            ancho = 100 * s.n / total
            tira.append(replace(s, x=round(x, 2), ancho=round(ancho, 2)))
            x += ancho
    resultados_hoy = _resultados(dias_hoy)
    pct = porcentaje_asistencia(resultados_hoy)
    retardos = sum(Incidencia.RETARDO in r.incidencias for r in resultados_hoy)
    fuera = sum(Incidencia.FUERA_DE_PUESTO in r.incidencias for r in resultados_hoy)

    # Historial: días laborales que ya cerraron en el puesto de todos.
    hasta = q.ultimo_dia_cerrado(empleados, ahora)
    desde = hasta - timedelta(days=DIAS_HISTORIAL - 1)
    historial = q.evaluar_periodo_lista(empleados, desde, hasta, ahora)
    laborales = sorted(
        {d.fecha for d in historial if d.resultado is not None and d.resultado.dia_laboral}
    )[-DIAS_GRAFICA:]
    semana = set(laborales[-DIAS_SEMANA:])
    faltas_dia: Counter[date] = Counter()
    retardos_dia: Counter[date] = Counter()
    faltas_servicio: Counter[int] = Counter()
    incid_semana: Counter[Incidencia] = Counter()
    salidas_ultimo = 0
    ultimo = laborales[-1] if laborales else None
    for d in historial:
        r = d.resultado
        if r is None or d.fecha not in laborales:
            continue
        if d.estado is EstadoMomento.FALTA:
            faltas_dia[d.fecha] += 1
            if d.fecha in semana:
                faltas_servicio[por_id[d.empleado_id].puesto.servicio_id] += 1
        if Incidencia.RETARDO in r.incidencias:
            retardos_dia[d.fecha] += 1
        if d.fecha in semana:
            incid_semana.update(r.incidencias)
        if d.fecha == ultimo and d.estado is EstadoMomento.SALIDA_FALTANTE:
            salidas_ultimo += 1

    # Los días de la semana de las gráficas, para la lista de Incidencias.
    rango = {"desde": min(semana), "hasta": max(semana)} if semana else {}
    # Incidencias por revisar: las mismas que la lista de Incidencias por omisión.
    rev_desde, rev_hasta = periodo_por_omision(hoy)
    por_revisar = sum(
        r.revision is None
        for r in renglones(
            empleados_del_periodo(base, rev_desde, rev_hasta), rev_desde, rev_hasta, ahora
        )
    )
    servicios = {e.puesto.servicio_id: e.puesto.servicio for e in empleados}
    zonas: dict[int, list[ResultadoDia]] = {}
    nombres_zona: dict[int, str] = {}
    for d in dias_hoy:
        z = por_id[d.empleado_id].puesto.servicio.ciudad.zona
        nombres_zona[z.pk] = z.nombre
        if d.resultado is not None:
            zonas.setdefault(z.pk, []).append(d.resultado)
        else:
            zonas.setdefault(z.pk, [])
    sin_calcular = conteo[p.ERROR]
    sin_atender = mensajes_sin_atender(empresa)
    cambios, total_cambios = cambios_recientes(ahora, empresa=empresa)
    cambios_falta, total_falta = cambios_recientes(ahora, AJUSTES_FALTA, empresa)
    atencion = [
        (
            sin_atender,
            "Mensajes sin atender",
            "Dudas enviadas desde el celular del puesto",
            _url("panel:mensajes", estado="sin_atender"),
        ),
        (
            conteo[EstadoMomento.SIN_ENTRADA],
            "Sin entrada",
            "Ya pasó su hora y la tolerancia",
            _url("panel:asistencia", estado=EstadoMomento.SIN_ENTRADA),
        ),
        (
            salidas_ultimo,
            "Sin salida el último día laboral",
            f"{p.fecha_larga(ultimo)}: su jornada quedó abierta"
            if ultimo
            else "Su jornada quedó abierta",
            _url("panel:asistencia", fecha=ultimo, estado=EstadoMomento.SALIDA_FALTANTE),
        ),
        (
            fuera,
            "Checaron fuera de su puesto",
            "Hoy",
            _url("panel:asistencia", incidencia=Incidencia.FUERA_DE_PUESTO),
        ),
        (
            sin_calcular,
            "Días que no se pudieron calcular",
            "Hoy: sin horario o sin reglas",
            _url("panel:asistencia", estado=p.ERROR),
        ),
    ]
    return _pagina(
        request,
        "panel/inicio.html",
        "inicio",
        total=total,
        estados=estados,
        tira=tira,
        pct=p.porcentaje_texto(pct),
        pct_href=_url("panel:asistencia"),
        retardos=retardos,
        retardos_href=_url("panel:asistencia", incidencia=Incidencia.RETARDO),
        por_revisar=por_revisar,
        por_revisar_href=_url("panel:incidencias", revision="pendiente"),
        dias_por_revisar=DIAS_POR_OMISION,
        atencion=atencion,
        mensajes_sin_atender=sin_atender,
        cambios=cambios,
        total_cambios=total_cambios,
        cambios_falta=cambios_falta,
        total_falta=total_falta,
        dias_cambios=DIAS_CAMBIOS,
        laborales=len(laborales),
        faltas=p.columnas(
            [
                (f, faltas_dia[f], _url("panel:asistencia", fecha=f, estado=EstadoMomento.FALTA))
                for f in laborales
            ],
            "faltas",
        ),
        retardos_cols=p.columnas(
            [
                (
                    f,
                    retardos_dia[f],
                    _url("panel:asistencia", fecha=f, incidencia=Incidencia.RETARDO),
                )
                for f in laborales
            ],
            "retardos",
        ),
        por_zona=p.barras(
            [
                (
                    nombres_zona[z],
                    porcentaje_asistencia(rs),
                    "presente",
                    _url("panel:asistencia", zona=z),
                )
                for z, rs in sorted(zonas.items(), key=lambda x: nombres_zona[x[0]])
            ],
            maximo=100,
        ),
        por_servicio=p.barras(
            [
                (
                    f"{servicios[s].nombre}, {servicios[s].ciudad.nombre}",
                    n,
                    "sin",
                    _url("panel:incidencias", incidencia=Incidencia.FALTA, servicio=s, **rango),
                )
                for s, n in faltas_servicio.most_common(5)
            ]
        ),
        por_incidencia=p.barras(
            [
                (
                    p.INCIDENCIAS[i],
                    incid_semana[i],
                    "espera",
                    _url("panel:incidencias", incidencia=i, **rango) if rango else None,
                )
                for i in _INCIDENCIAS_INICIO
            ]
        ),
        dias_semana=len(semana),
    )


@solo_administradores
@require_GET
def empleados(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    f = q.leer_filtros(request.GET, empresa=empresa_panel.actual_id(request))
    lista = list(q.filtrar(q.base(), f))
    pagina, resto = _paginar(request, lista)
    visibles: list[Empleado] = list(pagina.object_list)
    dias = q.evaluar_hoy(visibles, ahora)
    horarios = q.horarios_en({e.pk: dias[e.pk].fecha for e in visibles})
    filas = [_fila(e, dias[e.pk], horarios[e.pk], ahora) for e in visibles]
    return _pagina(
        request,
        "panel/empleados.html",
        "empleados",
        filtros=f,
        opciones=q.opciones(),
        filas=filas,
        pagina=pagina,
        resto=resto,
        total=len(lista),
    )


@solo_administradores
@require_GET
def asistencia(request: HttpRequest) -> HttpResponse:
    ahora = timezone.now()
    hoy = q.hoy_panel(ahora)
    f = q.leer_filtros(request.GET, empresa=empresa_panel.actual_id(request))
    maximo = q.hoy_mas_adelantado(ahora)
    fecha, aviso = q.leer_fecha(request.GET.get("fecha"), maximo)
    estado = request.GET.get("estado", "")
    estado = estado if estado in p.ESTADOS or estado == p.SIN_REGISTRAR else ""
    incidencia = request.GET.get("incidencia", "")
    incidencia = incidencia if incidencia in p.INCIDENCIAS else ""

    qs = q.filtrar(q.base(), f)
    if fecha is None:
        empleados_ = list(q.activos_entre(qs, hoy - timedelta(days=1), hoy + timedelta(days=1)))
        dias = q.evaluar_hoy(empleados_, ahora)
    else:
        empleados_ = list(q.activos_entre(qs, fecha, fecha))
        dias = q.evaluar_fecha(empleados_, fecha, ahora)
    del_grupo = [e for e in empleados_ if q.cuenta(dias[e.pk])]
    pct = porcentaje_asistencia(_resultados([dias[e.pk] for e in del_grupo]))

    def pasa(e: Empleado) -> bool:
        d = dias[e.pk]
        if estado == p.SIN_REGISTRAR:
            if q.valor_estado(d) not in p.ESTADOS_SIN_REGISTRAR:
                return False
        elif estado and q.valor_estado(d) != estado:
            return False
        return not incidencia or (
            d.resultado is not None and Incidencia(incidencia) in d.resultado.incidencias
        )

    visibles_todos = [e for e in del_grupo if pasa(e)]
    pagina, resto = _paginar(request, visibles_todos)
    visibles: list[Empleado] = list(pagina.object_list)
    horarios = q.horarios_en({e.pk: dias[e.pk].fecha for e in visibles})
    ajustes: dict[tuple[int, date], AjusteFalta] = {}
    if visibles:
        fechas = [dias[e.pk].fecha for e in visibles]
        ajustes = ajustes_de_falta([e.pk for e in visibles], min(fechas), max(fechas))
    filas = [
        _con_acciones(
            _fila(e, dias[e.pk], horarios[e.pk], ahora),
            dias[e.pk],
            ajustes.get((e.pk, dias[e.pk].fecha)),
            ahora,
        )
        for e in visibles
    ]
    volver = request.GET.urlencode()

    # Comparación con el mismo día de la semana anterior (día completo).
    antes = (fecha or hoy) - timedelta(days=7)
    previos = list(q.activos_entre(qs, antes, antes))
    dias_antes = q.evaluar_fecha(previos, antes, ahora)
    pct_antes = porcentaje_asistencia(_resultados([d for d in dias_antes.values() if q.cuenta(d)]))
    dia_texto = "Hoy" if fecha is None else p.fecha_larga(fecha)
    return _pagina(
        request,
        "panel/asistencia.html",
        "asistencia",
        filtros=f,
        opciones=q.opciones(),
        filas=filas,
        pagina=pagina,
        resto=resto,
        total=len(visibles_todos),
        fecha=fecha or hoy,
        fecha_es_hoy=fecha is None,
        hoy=hoy,
        maximo=maximo,
        aviso=aviso,
        estado=estado,
        incidencia=incidencia,
        estados=[
            (p.SIN_REGISTRAR, "Sin registrar"),
            *((v, t) for v, (t, _) in p.ESTADOS.items() if v != EstadoMomento.NO_APLICA),
        ],
        sin_registrar=p.SIN_REGISTRAR,
        volver=volver,
        incidencias=list(p.INCIDENCIAS.items()),
        dia_texto=dia_texto,
        comparacion=p.barras(
            [
                (
                    "Hoy (hasta ahora)" if fecha is None else p.fecha_corta(fecha),
                    pct,
                    "presente",
                    None,
                ),
                (
                    p.fecha_corta(antes),
                    pct_antes,
                    "espera",
                    _url("panel:asistencia", fecha=antes, **f.como_query()),
                ),
            ],
            maximo=100,
        ),
    )


@dataclass(frozen=True, slots=True)
class Celda:
    dia: int
    texto: str
    color: str
    titulo: str


def _celda(f: date, d: DiaEmpleado | None, vacaciones: bool) -> Celda:
    if d is None:  # día futuro
        texto, color = ("Vacaciones", "vac") if vacaciones else ("", "linea")
    elif d.error is not None:
        texto, color = "Sin calcular", p.estado(p.ERROR)[1]
    else:
        r = d.resultado
        incid = p.incidencias_texto(r)
        # Las incidencias van antes que descanso y fuera del periodo: una checada
        # en esos días es una anomalía que debe verse.
        if d.estado is EstadoMomento.FALTA:
            texto = "Falta marcada" if r is not None and r.falta else "Falta"
            color = "sin"
        elif incid:
            texto = incid[0] if len(incid) == 1 else f"{len(incid)} incidencias"
            graves = d.estado is EstadoMomento.SALIDA_FALTANTE
            color = "sin" if graves else "comida"
        elif d.estado is EstadoMomento.NO_APLICA:
            texto, color = "", "linea"
        elif d.estado is EstadoMomento.DESCANSO:
            texto, color = "Descanso", "linea"
        elif d.estado is EstadoMomento.VACACIONES:
            texto, color = "Vacaciones", "vac"
        elif d.estado is EstadoMomento.FALTA_QUITADA:
            texto, color = "Falta quitada", "linea"
        elif d.estado is EstadoMomento.POR_INGRESO:
            texto, color = "Por corrección de ingreso", "termino"
        elif r is not None and r.situacion is SituacionDia.EN_CURSO:
            texto, color = p.estado(q.valor_estado(d))
        else:
            texto, color = "Completo", "termino"
    detalle = texto
    if d is not None and d.estado is EstadoMomento.VACACIONES and texto != "Vacaciones":
        detalle = f"Vacaciones, {texto[0].lower()}{texto[1:]}"
    titulo = p.fecha_larga(f) + (f": {detalle}" if detalle else "")
    return Celda(f.day, texto, color, titulo)


def _corregibles(e: Empleado, desde: date, hasta: date) -> set[str]:
    dias = set(
        Checada.objects.filter(empleado=e, fecha_local__range=(desde, hasta)).values_list(
            "fecha_local", flat=True
        )
    )
    margen = (
        datetime.combine(desde - timedelta(days=1), datetime.min.time(), tzinfo=UTC),
        datetime.combine(hasta + timedelta(days=2), datetime.min.time(), tzinfo=UTC),
    )
    for instante, zona in Correccion.objects.filter(
        empleado=e, accion=AccionCorreccion.AGREGAR, instante_corregido__range=margen
    ).values_list("instante_corregido", "zona_horaria"):
        if instante is not None and zona:
            dias.add(fecha_local(instante, ZoneInfo(zona)))
    return {d.isoformat() for d in dias if desde <= d <= hasta}


def ficha_de(e: Empleado, hoy: date, horario: Horario | None = None) -> list[tuple[str, str]]:
    """Datos de la persona (D-066), para su panel y para el registro manual (D-067)."""
    ficha = [
        ("Empresa", e.empresa.nombre),
        ("Tipo", e.get_tipo_display()),
        ("Teléfono personal", p.telefono_texto(e.telefono) or "Sin registrar"),
        (
            "Nacimiento",
            f"{e.fecha_nacimiento:%d/%m/%Y} ({e.edad_en(hoy)} años)"
            if e.fecha_nacimiento
            else "Sin registrar",
        ),
        ("Género", e.get_genero_display()),
        ("Zona", e.puesto.servicio.ciudad.zona.nombre),
        ("Ciudad", e.puesto.servicio.ciudad.nombre),
        ("Servicio", e.puesto.servicio.nombre),
        ("Puesto", e.puesto.nombre),
        ("Horario", p.horario_texto(horario) if horario else "Sin horario"),
        ("Ingreso", f"{e.fecha_alta:%d/%m/%Y}"),
    ]
    if e.fecha_baja:
        ficha.append(("Baja", f"{e.fecha_baja:%d/%m/%Y}"))
    return ficha


@solo_administradores
@require_GET
def empleado(request: HttpRequest, pk: int) -> HttpResponse:
    ahora = timezone.now()
    e = get_object_or_404(q.base(), pk=pk)
    hoy = q.hoy_en_zona(e.puesto.zona_horaria, ahora)
    año, mes = q.leer_mes(request.GET.get("mes"), hoy)
    dias_mes = q.dias_del_mes(año, mes)
    hasta = min(dias_mes[-1], hoy)
    evaluados = {d.fecha: d for d in q.evaluar_periodo_lista([e], dias_mes[0], hasta, ahora)}
    vacaciones = list(vacaciones_vigentes().filter(empleado=e).order_by("-primer_dia"))
    en_vacaciones = {f for f in dias_mes for v in vacaciones if v.primer_dia <= f <= v.ultimo_dia}
    horario = q.horarios_en({e.pk: hoy})[e.pk]
    horarios_mes = q.horarios_por_fecha(e.pk, evaluados)

    lista = list(evaluados.values())
    resultados = _resultados(lista)
    esperados = [r for r in resultados if r.esperado]

    def n(i: Incidencia) -> int:
        return sum(i in r.incidencias for r in resultados)

    resumen = p.barras(
        [
            ("Faltas", sum(d.estado is EstadoMomento.FALTA for d in lista), "sin", None),
            ("Retardos", n(Incidencia.RETARDO), "comida", None),
            ("Comida corta", n(Incidencia.COMIDA_CORTA), "espera", None),
            ("Comida larga", n(Incidencia.COMIDA_LARGA), "espera", None),
            ("Salida faltante", n(Incidencia.SALIDA_FALTANTE), "sin", None),
        ]
    )
    ajustes = ajustes_de_falta([e.pk], dias_mes[0], hasta) if hasta >= dias_mes[0] else {}
    filas = [
        _con_acciones(
            _fila(e, d, horarios_mes[d.fecha], ahora, con_fecha=True),
            d,
            ajustes.get((e.pk, d.fecha)),
            ahora,
        )
        for d in reversed(lista)
        if d.error is not None
        or (d.resultado is not None and d.resultado.checadas)
        or d.estado not in (EstadoMomento.DESCANSO, EstadoMomento.NO_APLICA)
    ]
    previo = dias_mes[0] - timedelta(days=1)
    siguiente = dias_mes[-1] + timedelta(days=1)
    ficha = ficha_de(e, hoy, horario)
    iniciales = "".join(x[0] for x in e.nombre_completo.split()[:2]).upper()
    return _pagina(
        request,
        "panel/empleado.html",
        "empleados",
        e=e,
        ficha=ficha,
        iniciales=iniciales,
        mes_texto=p.mes_texto(año, mes),
        mes_valor=f"{año:04d}-{mes:02d}",
        mes_max=f"{hoy.year:04d}-{hoy.month:02d}",
        mes_previo=f"{previo.year:04d}-{previo.month:02d}" if previo >= q.PRIMERA_FECHA else None,
        mes_siguiente=f"{siguiente.year:04d}-{siguiente.month:02d}" if siguiente <= hoy else None,
        con_entrada=sum(r.asistio for r in esperados),
        esperados=len(esperados),
        resumen=resumen,
        vacaciones=[
            (p.fecha_corta(v.primer_dia), p.fecha_corta(v.ultimo_dia), v.pk) for v in vacaciones
        ],
        # Días con checadas del celular o registros manuales: se pueden corregir.
        corregibles=_corregibles(e, dias_mes[0], dias_mes[-1]),
        # Días en que se puede hacer un registro manual: hasta hoy y en su periodo.
        registrables={
            f.isoformat()
            for f in dias_mes
            if e.fecha_alta <= f <= hoy and (e.fecha_baja is None or f <= e.fecha_baja)
        },
        encabezados=("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"),
        hueco=range(dias_mes[0].weekday()),
        celdas=[_celda(f, evaluados.get(f), f in en_vacaciones) for f in dias_mes],
        filas=filas,
        movimientos=_movimientos(e),
        # Con baja futura sigue trabajando: se puede cambiar de puesto hasta su baja.
        trabaja=e.fecha_baja is None or e.fecha_baja >= hoy,
        zona_texto=e.puesto.get_zona_horaria_display(),
        horario=horario,
    )
