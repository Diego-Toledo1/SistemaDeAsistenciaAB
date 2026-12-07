"""Catálogos (parte 7a, D-105): empresas y lugares (zona, ciudad, servicio, puesto).

Las reglas están en ``catalogos.servicios``; aquí solo se leen los datos del
navegador, se muestran y se regresa a la lista. Todo cambio va por POST con CSRF.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.catalogos import servicios as s
from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.comun.ip import ip_cliente
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.views import _pagina, _url

SECCION = "catalogos"
SEP = " \u203a "  # comilla angular entre niveles (zona, ciudad, servicio)


@dataclass(slots=True)
class NodoServicio:
    obj: Servicio
    puestos: list[Puesto] = field(default_factory=list)


@dataclass(slots=True)
class NodoCiudad:
    obj: Ciudad
    servicios: list[NodoServicio] = field(default_factory=list)


@dataclass(slots=True)
class NodoZona:
    obj: Zona
    ciudades: list[NodoCiudad] = field(default_factory=list)

    @property
    def puestos(self) -> int:
        return sum(len(sv.puestos) for c in self.ciudades for sv in c.servicios)


def _entero(valor: str | None) -> int | None:
    texto = (valor or "")[:12]
    # Solo dígitos ASCII: "²" cuenta como dígito para isdigit() pero int() lo rechaza.
    return int(texto) if texto.isascii() and texto.isdigit() else None


def _nivel(clave: str | None) -> s.Nivel:
    nivel = s.NIVELES.get(clave or "")
    if nivel is None:
        raise Http404
    return nivel


def _obj(nivel: s.Nivel, pk: int | None) -> Any:
    relacionados = {
        "ciudad": ("zona",),
        "servicio": ("ciudad__zona",),
        "puesto": ("servicio__ciudad__zona",),
    }.get(nivel.clave, ())
    obj = nivel.modelo.objects.select_related(*relacionados).filter(pk=pk).first()
    if obj is None:
        raise Http404
    return obj


def _zona_de(nivel: s.Nivel, obj: Any) -> int | None:
    if nivel.clave == "zona":
        return int(obj.pk)
    if nivel.clave == "ciudad":
        return int(obj.zona_id)
    if nivel.clave == "servicio":
        return int(obj.ciudad.zona_id)
    if nivel.clave == "puesto":
        return int(obj.servicio.ciudad.zona_id)
    return None


def ruta(nivel: s.Nivel, obj: Any) -> str:
    """Dónde está, para leerlo de un vistazo: zona, ciudad y servicio."""
    if nivel.clave == "ciudad":
        return str(obj.zona.nombre)
    if nivel.clave == "servicio":
        return SEP.join([obj.ciudad.zona.nombre, obj.ciudad.nombre])
    if nivel.clave == "puesto":
        sv = obj.servicio
        return SEP.join([sv.ciudad.zona.nombre, sv.ciudad.nombre, sv.nombre])
    return ""


def _a_la_lista(nivel: s.Nivel, obj: Any) -> HttpResponse:
    params: dict[str, Any] = {}
    zona = _zona_de(nivel, obj)
    if zona is not None:
        params["zona"] = zona
    if not s.activo(obj, nivel):
        params["inactivos"] = 1
    return redirect(_url("panel:catalogos", **params) + f"#{nivel.clave}-{obj.pk}")


# --- Lista ----------------------------------------------------------------------


def _activos(qs: Any, campo: str, inactivos: bool) -> Any:
    return qs if inactivos else qs.filter(**{campo: True})


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    inactivos = request.GET.get("inactivos") == "1"
    zona_id = _entero(request.GET.get("zona"))
    hoy = timezone.localdate()
    vigente = Q(empleados__fecha_baja__isnull=True) | Q(empleados__fecha_baja__gte=hoy)

    empresas = _activos(Empresa.objects.all(), "activa", inactivos).annotate(
        personas=Count("empleados", filter=vigente, distinct=True)
    )
    todas_zonas = list(Zona.objects.all())
    zonas = _activos(Zona.objects.all(), "activa", inactivos)
    if zona_id is not None:
        zonas = zonas.filter(pk=zona_id)
    nodos = {z.pk: NodoZona(z) for z in zonas}
    ciudades: dict[int, NodoCiudad] = {}
    for c in _activos(Ciudad.objects.filter(zona__in=nodos), "activa", inactivos):
        ciudades[c.pk] = NodoCiudad(c)
        nodos[c.zona_id].ciudades.append(ciudades[c.pk])
    servicios: dict[int, NodoServicio] = {}
    for sv in _activos(Servicio.objects.filter(ciudad__in=ciudades), "activo", inactivos):
        servicios[sv.pk] = NodoServicio(sv)
        ciudades[sv.ciudad_id].servicios.append(servicios[sv.pk])
    puestos = _activos(Puesto.objects.filter(servicio__in=servicios), "activo", inactivos)
    for pu in puestos.annotate(
        personas=Count("empleados", filter=vigente, distinct=True),
        celulares=Count(
            "dispositivos", filter=Q(dispositivos__revocado_en__isnull=True), distinct=True
        ),
    ):
        servicios[pu.servicio_id].puestos.append(pu)

    arbol = list(nodos.values())
    return _pagina(
        request,
        "panel/catalogos.html",
        SECCION,
        empresas=list(empresas),
        arbol=arbol,
        # Abiertas si son pocas o si se eligió una; si no, cerradas para ubicarse.
        abiertas=zona_id is not None or len(arbol) <= 2,
        todas_zonas=todas_zonas,
        zona_id=zona_id,
        inactivos=inactivos,
        zonas_horarias=dict(ZONAS_HORARIAS_MX),
    )


# --- Agregar y cambiar ----------------------------------------------------------


def _zona_sugerida(padre: Servicio) -> str:
    """La de los otros puestos del servicio, si todos coinciden."""
    zonas = set(padre.puestos.values_list("zona_horaria", flat=True))
    return zonas.pop() if len(zonas) == 1 else ""


def _formulario(
    request: HttpRequest,
    nivel: s.Nivel,
    *,
    obj: Any = None,
    padre: Any = None,
    nombre: str = "",
    zona_horaria: str = "",
    error: str = "",
    error_zona: str = "",
) -> HttpResponse:
    padre_nivel = s.NIVELES[nivel.padre] if nivel.padre else None
    fija = nivel.clave == "puesto" and obj is not None and s.tiene_registros(obj)
    return _pagina(
        request,
        "panel/catalogo_form.html",
        SECCION,
        nivel=nivel,
        obj=obj,
        padre=padre,
        padre_ruta=(
            SEP.join(x for x in (ruta(padre_nivel, padre), padre.nombre) if x)
            if padre is not None and padre_nivel is not None
            else ""
        ),
        nombre=nombre,
        zona_horaria=zona_horaria,
        zonas_horarias=ZONAS_HORARIAS_MX,
        zona_fija=fija,
        error=error,
        error_zona=error_zona,
        maximo=s.nombre_maximo(nivel),
        cancelar=(
            _url("panel:catalogos", zona=_zona_de(padre_nivel, padre))
            if padre is not None and padre_nivel is not None
            else _url("panel:catalogos")
        ),
    )


@solo_administradores
@require_http_methods(["GET", "POST"])
def nuevo(request: HttpRequest) -> HttpResponse:
    datos = request.POST if request.method == "POST" else request.GET
    nivel = _nivel(datos.get("nivel"))
    padre = None
    if nivel.padre is not None:
        padre = _obj(s.NIVELES[nivel.padre], _entero(datos.get("padre")))
    if request.method == "GET":
        sugerida = _zona_sugerida(padre) if padre is not None and nivel.clave == "puesto" else ""
        return _formulario(request, nivel, padre=padre, zona_horaria=sugerida)
    nombre = datos.get("nombre", "")[:1000]
    zona = datos.get("zona_horaria", "")[:60]
    try:
        obj = s.crear(
            nivel,
            padre.pk if padre is not None else None,
            nombre,
            zona,
            _autor(request),
            ip_cliente(request),
        )
    except s.YaGuardado as ya:
        messages.info(request, "Ya estaba guardado.")
        return _a_la_lista(nivel, _obj(nivel, ya.obj.pk))
    except s.CatalogoInvalido as ex:
        es_zona = isinstance(ex, s.ZonaInvalida)
        return _formulario(
            request,
            nivel,
            padre=padre,
            nombre=nombre,
            zona_horaria=zona,
            error="" if es_zona else str(ex),
            error_zona=str(ex) if es_zona else "",
        )
    messages.success(request, f"Guardado: {obj.nombre}.")
    return _a_la_lista(nivel, _obj(nivel, obj.pk))


@solo_administradores
@require_http_methods(["GET", "POST"])
def cambiar(request: HttpRequest, nivel: str, pk: int) -> HttpResponse:
    n = _nivel(nivel)
    obj = _obj(n, pk)
    if request.method == "GET":
        return _formulario(
            request, n, obj=obj, nombre=obj.nombre, zona_horaria=getattr(obj, "zona_horaria", "")
        )
    nombre = request.POST.get("nombre", "")[:1000]
    zona = request.POST.get("zona_horaria", getattr(obj, "zona_horaria", ""))[:60]
    try:
        cambio = s.cambiar(n, obj.pk, nombre, zona, _autor(request), ip_cliente(request))
    except s.CatalogoInvalido as ex:
        es_zona = isinstance(ex, s.ZonaInvalida)
        return _formulario(
            request,
            n,
            obj=obj,
            nombre=nombre,
            zona_horaria=zona,
            error="" if es_zona else str(ex),
            error_zona=str(ex) if es_zona else "",
        )
    obj = _obj(n, obj.pk)
    if cambio:
        messages.success(request, f"Guardado: {obj.nombre}.")
    else:
        messages.info(request, "No hubo cambios.")
    return _a_la_lista(n, obj)


@solo_administradores
@require_http_methods(["GET", "POST"])
def estado(request: HttpRequest, nivel: str, pk: int) -> HttpResponse:
    n = _nivel(nivel)
    obj = _obj(n, pk)
    error = ""
    if request.method == "POST":
        quiere = request.POST.get("activo")
        if quiere not in ("0", "1"):
            raise Http404
        try:
            hecho = s.cambiar_estado(n, obj.pk, quiere == "1", _autor(request), ip_cliente(request))
        except s.CatalogoInvalido as ex:
            error = str(ex)
        else:
            obj = _obj(n, obj.pk)
            if not hecho:
                messages.info(request, "Ya estaba así.")
            elif quiere == "1":
                messages.success(request, f"Reactivado: {obj.nombre}.")
            else:
                messages.success(request, f"Desactivado: {obj.nombre}.")
            return _a_la_lista(n, obj)
    return _pagina(
        request,
        "panel/catalogo_estado.html",
        SECCION,
        nivel=n,
        obj=obj,
        ruta=ruta(n, obj),
        activo=s.activo(obj, n),
        impacto=s.impacto(n, obj),
        # Sin un error del envío, el bloqueo se avisa antes de intentar.
        error=error or s.bloqueo(n, s.impacto(n, obj), not s.activo(obj, n)),
        volver=_url("panel:catalogos", zona=_zona_de(n, obj), inactivos=1),
    )
