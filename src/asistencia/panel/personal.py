"""Alta y datos del personal (parte 7b, D-105, D-111).

Las reglas están en ``personal.empleados``; aquí se leen los datos del
navegador y se muestran los errores junto a su campo. Todo cambio va por POST
con CSRF.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from asistencia.catalogos.models import Empresa, Puesto
from asistencia.comun.ip import ip_cliente
from asistencia.dominio.identificacion import normalizar_nombre
from asistencia.panel import presentacion as p
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor, _empleado, _texto_puesto
from asistencia.panel.formularios import (
    AltaForm,
    BajaForm,
    DatosForm,
    IngresoForm,
    MotivoForm,
    PuestoForm,
)
from asistencia.panel.views import _pagina
from asistencia.personal import empleados as servicio
from asistencia.personal.models import Horario

SECCION = "empleados"


def _opciones() -> dict[str, list[tuple[int, str]]]:
    puestos = Puesto.objects.filter(activo=True).select_related("servicio__ciudad__zona")
    return {
        "empresas": [(e.pk, e.nombre) for e in Empresa.objects.filter(activa=True)],
        "puestos": sorted(((pu.pk, _texto_puesto(pu)) for pu in puestos), key=lambda x: x[1]),
        "horarios": [
            (h.pk, f"{h.nombre}: {p.horario_texto(h.a_dominio())}")
            for h in Horario.objects.filter(activo=True).order_by("hora_entrada", "nombre")
        ],
    }


def _persona(datos: dict[str, Any]) -> servicio.DatosPersona:
    return servicio.DatosPersona(
        nombre_completo=datos["nombre_completo"],
        tipo=datos["tipo"],
        telefono=datos.get("telefono") or "",
        fecha_nacimiento=datos.get("fecha_nacimiento"),
        genero=datos["genero"],
    )


def _errores_crudos(request: HttpRequest, form: Any) -> None:
    """Con el formulario inválido el servicio no corre: se agregan los errores
    del nombre y el teléfono para que se vean todos en un solo envío (D-117)."""
    extra: dict[str, str] = {}
    if "nombre_completo" in form.fields:
        extra = servicio.errores_de_lo_escrito(
            request.POST.get("nombre_completo", "")[:1000], request.POST.get("telefono", "")[:100]
        )
    if "motivo" in form.fields:
        try:
            servicio.revisar_motivo(request.POST.get("motivo", "")[:1000])
        except servicio.DatosInvalidos as ex:
            extra.update(ex.errores)
    for campo, mensaje in extra.items():
        if campo in form.fields and campo not in form.errors:
            form.add_error(campo, mensaje[:1].lower() + mensaje[1:])


def _error(form: Any, ex: servicio.DatosInvalidos) -> str:
    """Pone cada error junto a su campo; los que no tienen campo van arriba."""
    generales = []
    for campo, mensaje in ex.errores.items():
        if campo in form.fields:
            form.add_error(campo, mensaje[:1].lower() + mensaje[1:])
        else:
            generales.append(mensaje)
    return " ".join(generales)


@solo_administradores
@require_http_methods(["GET", "POST"])
def alta(request: HttpRequest) -> HttpResponse:
    opciones = _opciones()
    form = AltaForm(request.POST if request.method == "POST" else None, **opciones)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        d = form.cleaned_data
        datos = servicio.DatosAlta(
            persona=_persona(d),
            empresa_id=d["empresa"],
            puesto_id=d["puesto"],
            horario_id=d["horario"],
            fecha_alta=d["fecha_alta"],
        )
        try:
            e = servicio.dar_de_alta(datos, _autor(request), ip_cliente(request))
        except servicio.YaGuardado as ya:
            messages.info(request, "Esa alta ya estaba guardada.")
            return redirect(reverse("panel:empleado", args=[ya.empleado.pk]))
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            messages.success(
                request,
                f"Alta guardada: {e.nombre_completo}. Para checar debe escribir su nombre"
                " completo tal como quedó aquí.",
            )
            return redirect(reverse("panel:empleado", args=[e.pk]))
    return _pagina(
        request,
        "panel/empleado_form.html",
        SECCION,
        form=form,
        error=error,
        alta=True,
        sin_horarios=not opciones["horarios"],
        cancelar=reverse("panel:empleados"),
    )


@solo_administradores
@require_http_methods(["GET", "POST"])
def datos(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    inicial = {c: getattr(e, c) for c in servicio.CAMPOS_EDITABLES}
    form = DatosForm(request.POST if request.method == "POST" else None, initial=inicial)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        try:
            cambiados = servicio.cambiar_datos(
                e.pk, _persona(form.cleaned_data), _autor(request), ip_cliente(request)
            )
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            if not cambiados:
                messages.info(request, "No hubo cambios.")
            elif normalizar_nombre(e.nombre_completo) != normalizar_nombre(
                form.cleaned_data["nombre_completo"]
            ):
                messages.success(
                    request,
                    "Datos guardados. Avísale que ahora debe checar con el nombre nuevo.",
                )
            else:
                messages.success(request, "Datos guardados.")
            return redirect(reverse("panel:empleado", args=[e.pk]))
    return _pagina(
        request,
        "panel/empleado_form.html",
        SECCION,
        form=form,
        error=error,
        alta=False,
        e=e,
        cancelar=reverse("panel:empleado", args=[e.pk]),
    )


# --- Baja y cambio de puesto (parte 7b2) ----------------------------------------------


def _a_su_panel(e: Any) -> HttpResponse:
    return redirect(reverse("panel:empleado", args=[e.pk]))


@solo_administradores
@require_http_methods(["GET", "POST"])
def baja(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    if e.fecha_baja is not None and request.method == "GET":
        return redirect(reverse("panel:deshacer_baja", args=[e.pk]))
    form = BajaForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        d = form.cleaned_data
        try:
            servicio.dar_de_baja(
                e.pk, d["fecha"], d["motivo"], _autor(request), ip_cliente(request)
            )
        except servicio.YaGuardado:
            messages.info(request, "Esa baja ya estaba guardada.")
            return _a_su_panel(e)
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            messages.success(
                request,
                f"Baja guardada: {e.nombre_completo}, último día {d['fecha']:%d/%m/%Y}."
                " Desde el día siguiente el celular ya no la reconoce.",
            )
            return _a_su_panel(e)
    return _pagina(request, "panel/baja.html", SECCION, e=e, form=form, error=error)


@solo_administradores
@require_http_methods(["GET", "POST"])
def deshacer_baja(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    if e.fecha_baja is None and request.method == "GET":
        return _a_su_panel(e)
    form = MotivoForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        try:
            servicio.deshacer_baja(
                e.pk, form.cleaned_data["motivo"], _autor(request), ip_cliente(request)
            )
        except servicio.YaGuardado:
            messages.info(request, "La baja ya estaba deshecha.")
            return _a_su_panel(e)
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            messages.success(request, f"Baja deshecha: {e.nombre_completo} vuelve a estar activa.")
            return _a_su_panel(e)
    return _pagina(request, "panel/deshacer_baja.html", SECCION, e=e, form=form, error=error)


@solo_administradores
@require_http_methods(["GET", "POST"])
def puesto(request: HttpRequest, pk: int) -> HttpResponse:
    e = _empleado(pk)
    puestos = _opciones()["puestos"]
    form = PuestoForm(request.POST if request.method == "POST" else None, puestos=puestos)
    error = ""
    if request.method == "POST" and not form.is_valid():
        _errores_crudos(request, form)
    elif request.method == "POST":
        d = form.cleaned_data
        try:
            servicio.cambiar_puesto(
                e.pk, d["puesto"], d["desde"], d["motivo"], _autor(request), ip_cliente(request)
            )
        except servicio.YaGuardado:
            messages.info(request, "Ese cambio de puesto ya estaba guardado.")
            return _a_su_panel(e)
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
        else:
            texto = f"Cambio de puesto guardado desde el {d['desde']:%d/%m/%Y}"
            siguiente = servicio.cambio_siguiente(e, d["desde"])
            if siguiente is not None:
                texto += (
                    f". Vale hasta el día anterior al {siguiente.vigente_desde:%d/%m/%Y},"
                    f" cuando pasó a {_texto_puesto(siguiente.puesto)}"
                )
            messages.success(request, texto + ".")
            return _a_su_panel(e)
    return _pagina(
        request,
        "panel/cambiar_puesto.html",
        SECCION,
        e=e,
        form=form,
        error=error,
        actual=_texto_puesto(e.puesto),
    )


@solo_administradores
@require_http_methods(["GET", "POST"])
def ingreso(request: HttpRequest, pk: int) -> HttpResponse:
    """Corregir la fecha de ingreso (D-155): revisar lo que cambia y después guardar."""
    e = _empleado(pk)
    paso = request.POST.get("paso", "") if request.method == "POST" else ""
    if paso in ("revisar", "guardar"):
        form = IngresoForm(request.POST)
    else:
        # "Cambiar algo" vuelve al formulario con lo escrito, sin marcar errores.
        form = IngresoForm(
            initial={k: request.POST.get(k, "") for k in ("fecha", "motivo")} if paso else None
        )
    error, efecto, motivo = "", None, ""
    if paso in ("revisar", "guardar") and not form.is_valid():
        _errores_crudos(request, form)
    elif paso in ("revisar", "guardar"):
        d = form.cleaned_data
        try:
            if paso == "guardar":
                esperada = _fecha_vista(request.POST.get("version", ""))
                if esperada is None:
                    # Sin la fecha que se vio al revisar no se sabe qué se confirmó.
                    raise servicio.DatosInvalidos("La página estaba incompleta: revisa de nuevo.")
                hecho = servicio.corregir_ingreso(
                    e.pk,
                    d["fecha"],
                    d["motivo"],
                    _autor(request),
                    ip_cliente(request),
                    esperada=esperada,
                )
                messages.success(
                    request,
                    f"Fecha de ingreso corregida: del {hecho.antes:%d/%m/%Y}"
                    f" al {hecho.despues:%d/%m/%Y}.",
                )
                return _a_su_panel(e)
            motivo, efecto = _revisar_ingreso(e, d["fecha"], d["motivo"])
        except servicio.YaGuardado:
            messages.info(request, "Esa fecha de ingreso ya estaba guardada.")
            return _a_su_panel(e)
        except servicio.DatosInvalidos as ex:
            error = _error(form, ex)
    return _pagina(
        request,
        "panel/ingreso.html",
        SECCION,
        e=e,
        form=form,
        error=error,
        efecto=efecto,
        motivo=motivo,
        version=e.fecha_alta.isoformat(),
        puesto_texto=_texto_puesto(efecto.puesto) if efecto else "",
    )


def _revisar_ingreso(e: Any, fecha: date, texto_motivo: str) -> tuple[str, Any]:
    """Revisa fecha y motivo juntos: todos los errores en un solo envío."""
    errores: dict[str, str] = {}
    motivo, efecto = "", None
    try:
        motivo = servicio.revisar_motivo(texto_motivo)
    except servicio.DatosInvalidos as ex:
        errores.update(ex.errores)
    try:
        efecto = servicio.revisar_ingreso(e, fecha)
    except servicio.DatosInvalidos as ex:
        errores = {**ex.errores, **errores}
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise servicio.DatosInvalidos(mensaje, campo, errores)
    return motivo, efecto


def _fecha_vista(valor: str) -> date | None:
    try:
        return date.fromisoformat(valor)
    except ValueError:
        return None
