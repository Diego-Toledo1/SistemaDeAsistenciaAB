"""Alta y datos del personal (parte 7b, D-105, D-111).

Las reglas están en ``personal.empleados``; aquí se leen los datos del
navegador y se muestran los errores junto a su campo. Todo cambio va por POST
con CSRF.
"""

from __future__ import annotations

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
from asistencia.panel.formularios import AltaForm, DatosForm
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
            for h in Horario.objects.order_by("hora_entrada", "nombre")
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
    extra = servicio.errores_de_lo_escrito(
        request.POST.get("nombre_completo", "")[:1000], request.POST.get("telefono", "")[:100]
    )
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
