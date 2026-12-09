"""Horarios (D-124): catálogo de horarios y el horario de cada persona.

Las reglas están en ``personal.horarios``; aquí se leen los datos del navegador,
se muestran los errores junto a su campo y se regresa. Todo cambio va por POST
con CSRF.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Any

from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from asistencia.comun.ip import ip_cliente
from asistencia.dominio.evaluacion import HorarioInvalido
from asistencia.panel import consultas as q
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor, _empleado
from asistencia.panel.formularios import AsignarHorarioForm, HorarioForm
from asistencia.panel.personal import _error, _errores_crudos
from asistencia.panel.views import _pagina, _url
from asistencia.personal import horarios as servicio
from asistencia.personal.empleados import DatosInvalidos, YaGuardado
from asistencia.personal.models import AsignacionHorario, Empleado, Horario

SECCION = "horarios"


def horas_texto(h: Horario) -> str:
    try:
        return p.horario_texto(h.a_dominio())
    except HorarioInvalido:  # guardado fuera del panel y no válido: no tumba la página
        return f"{p.hora_12(h.hora_entrada)}, {p.duracion_texto(h.duracion_min)} (no válido)"


def opcion(h: Horario) -> str:
    return f"{h.nombre}: {horas_texto(h)}"


def opciones_activas() -> list[tuple[int, str]]:
    return [
        (h.pk, opcion(h))
        for h in Horario.objects.filter(activo=True).order_by("hora_entrada", "nombre")
    ]


def _sin_horario_hoy(hoy: Any) -> int:
    """Personas activas hoy sin horario: sus días salen sin calcular."""
    con = AsignacionHorario.objects.filter(vigente_desde__lte=hoy).values("empleado_id")
    return (
        Empleado.objects.filter(fecha_alta__lte=hoy)
        .exclude(fecha_baja__lt=hoy)
        .exclude(pk__in=con)
        .count()
    )


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    hoy = q.hoy_panel(timezone.now())
    inactivos = request.GET.get("inactivos") == "1"
    personas = servicio.personas_por_horario(hoy)
    qs = Horario.objects.order_by("hora_entrada", "nombre")
    if not inactivos:
        qs = qs.filter(activo=True)
    usados = set(AsignacionHorario.objects.values_list("horario_id", flat=True).distinct())
    filas = [
        {
            "h": h,
            "horas": horas_texto(h),
            "duracion": p.duracion_texto(h.duracion_min),
            "personas": personas.get(h.pk, 0),
            "usado": h.pk in usados,
        }
        for h in qs
    ]
    por_hora: Counter[Any] = Counter()
    for h in Horario.objects.filter(pk__in=personas):
        por_hora[h.hora_entrada] += personas[h.pk]
    grafica = p.barras(
        [(p.hora_12(hora), n, "presente", None) for hora, n in sorted(por_hora.items())]
    )
    return _pagina(
        request,
        "panel/horarios.html",
        SECCION,
        filas=filas,
        inactivos=inactivos,
        grafica=grafica,
        sin_horario=_sin_horario_hoy(hoy),
        hay_inactivos=Horario.objects.filter(activo=False).exists(),
    )


def _datos(form: HorarioForm) -> servicio.DatosHorario:
    d = form.cleaned_data
    return servicio.DatosHorario(nombre=d["nombre"], entrada=d["entrada"], salida=d["salida"])


@solo_administradores
@require_http_methods(["GET", "POST"])
def nuevo(request: HttpRequest) -> HttpResponse:
    form = HorarioForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            h = servicio.crear(_datos(form), _autor(request), ip_cliente(request))
        except servicio.HorarioYaGuardado:
            messages.info(request, "Ese horario ya estaba guardado.")
            return redirect(reverse("panel:horarios"))
        except DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            messages.success(request, f"Horario guardado: {opcion(h)}")
            return redirect(reverse("panel:horarios"))
    return _pagina(
        request,
        "panel/horario_form.html",
        SECCION,
        form=form,
        error=error,
        obj=None,
        maximo=servicio.NOMBRE_MAXIMO,
    )


@solo_administradores
@require_http_methods(["GET", "POST"])
def cambiar(request: HttpRequest, pk: int) -> HttpResponse:
    h = get_object_or_404(Horario, pk=pk)
    usado = servicio.usado(h)
    inicial = {
        "nombre": h.nombre,
        "entrada": h.hora_entrada.strftime("%H:%M"),
        "salida": _salida(h),
    }
    form = HorarioForm(request.POST if request.method == "POST" else None, initial=inicial)
    if usado:  # ya asignado: solo el nombre; las horas que se envíen no se leen
        del form.fields["entrada"], form.fields["salida"]
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            if usado:
                cambiados = servicio.renombrar(
                    h.pk, form.cleaned_data["nombre"], _autor(request), ip_cliente(request)
                )
            else:
                cambiados = servicio.cambiar(
                    h.pk, _datos(form), _autor(request), ip_cliente(request)
                )
        except DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            if cambiados:
                messages.success(request, "Horario guardado.")
            else:
                messages.info(request, "No hubo cambios.")
            return redirect(reverse("panel:horarios"))
    return _pagina(
        request,
        "panel/horario_form.html",
        SECCION,
        form=form,
        error=error,
        obj=h,
        usado=usado,
        horas=horas_texto(h),
        maximo=servicio.NOMBRE_MAXIMO,
    )


def _salida(h: Horario) -> str:
    minutos = h.hora_entrada.hour * 60 + h.hora_entrada.minute + h.duracion_min
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


@solo_administradores
@require_http_methods(["GET", "POST"])
def estado(request: HttpRequest, pk: int) -> HttpResponse:
    h = get_object_or_404(Horario, pk=pk)
    if request.method == "POST":
        valor = request.POST.get("activo", "")
        if valor not in ("0", "1"):
            raise Http404
        activo = valor == "1"
        try:
            cambio = servicio.cambiar_estado(h.pk, activo, _autor(request), ip_cliente(request))
        except DatosInvalidos as ex:
            messages.error(request, str(ex))
        else:
            if not cambio:
                messages.info(request, "Ya estaba así.")
            else:
                hecho = "reactivado" if activo else "desactivado"
                messages.success(request, f"Horario {hecho}: {h.nombre}.")
        return redirect(_url("panel:horarios", inactivos="1" if not activo else ""))
    personas = servicio.personas_por_horario(q.hoy_panel(timezone.now())).get(h.pk, 0)
    return _pagina(
        request,
        "panel/horario_estado.html",
        SECCION,
        h=h,
        horas=horas_texto(h),
        activo=h.activo,
        personas=personas,
    )


# --- Horario de una persona ---------------------------------------------------------


@solo_administradores
@require_http_methods(["GET", "POST"])
def asignar(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    hoy = q.hoy_en_zona(e.puesto.zona_horaria, timezone.now())
    opciones = opciones_activas()
    form = AsignarHorarioForm(
        request.POST if request.method == "POST" else None,
        horarios=opciones,
        initial={"desde": _desde_inicial(request, e, hoy).isoformat()},
    )
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        d = form.cleaned_data
        try:
            servicio.asignar(
                e.pk, d["horario"], d["desde"], d["motivo"], _autor(request), ip_cliente(request)
            )
        except YaGuardado:
            messages.info(request, "Ese cambio de horario ya estaba guardado.")
            return redirect(_ficha(e, d["desde"]))
        except DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            texto = f"Horario guardado desde el {d['desde']:%d/%m/%Y}"
            siguiente = servicio.cambio_siguiente(e, d["desde"])
            if siguiente is not None:
                texto += (
                    f". Vale hasta el día anterior al {siguiente.vigente_desde:%d/%m/%Y},"
                    f" cuando cambia a {opcion(siguiente.horario)}"
                )
            else:
                texto += "."
            messages.success(request, texto)
            return redirect(_ficha(e, d["desde"]))
    actual = servicio.horario_en(e, hoy)
    return _pagina(
        request,
        "panel/asignar_horario.html",
        "empleados",
        e=e,
        form=form,
        error=error,
        actual=opcion(actual.horario) if actual else "",
        historial=[(a, opcion(a.horario)) for a in servicio.historial(e)],
        sin_opciones=not opciones,
        pista_desde=(
            "Una fecha pasada corrige sus días desde entonces; también se puede programar"
            f" hasta {servicio.DIAS_ADELANTE_HORARIO} días adelante."
        ),
    )


def _desde_inicial(request: HttpRequest, e: Empleado, hoy: date) -> date:
    """El día desde el que se pulsó "Asignar horario" (para que ese día ya se
    calcule) o, si no viene o no sirve, hoy."""
    texto = request.GET.get("desde", "")
    dia = None
    if texto.isascii() and len(texto) == 10:
        try:
            dia = date.fromisoformat(texto)
        except ValueError:
            dia = None
    if dia is None or not (e.fecha_alta <= dia <= hoy):
        dia = hoy
    return max(dia, e.fecha_alta)


def _ficha(e: Empleado, fecha: Any) -> str:
    return reverse("panel:empleado", args=[e.pk]) + f"?mes={fecha:%Y-%m}"
