"""Códigos de activación y revocación desde el admin de Django (D-031).

Solo lectura salvo dos acciones: generar un código y revocar celulares. Todo
pasa por ``servicios``, que lo anota en la bitácora.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import forms
from django.contrib import admin, messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.views.decorators.debug import sensitive_variables

from asistencia.catalogos.models import Puesto
from asistencia.comun.ip import ip_cliente
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import CodigoActivacion, Dispositivo

if TYPE_CHECKING:
    _AdminCodigo = admin.ModelAdmin[CodigoActivacion]
    _AdminDispositivo = admin.ModelAdmin[Dispositivo]
else:  # ModelAdmin solo es genérico para el verificador de tipos
    _AdminCodigo = _AdminDispositivo = admin.ModelAdmin


def _actor(request: HttpRequest) -> User:
    if not isinstance(request.user, User):
        raise PermissionDenied
    return request.user


class _PuestoCompleto(forms.ModelChoiceField):  # type: ignore[type-arg]
    # El nombre del puesto se repite entre servicios: se muestra completo.
    def label_from_instance(self, obj: Any) -> str:
        return f"{obj.nombre} ({obj.servicio})"


class GenerarCodigoForm(forms.Form):
    puesto = _PuestoCompleto(
        queryset=Puesto.objects.filter(activo=True).select_related("servicio__ciudad__zona")
    )


class _SoloLectura:
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(CodigoActivacion)
class CodigoActivacionAdmin(_SoloLectura, _AdminCodigo):
    list_display = ["puesto", "creado_por", "creado_en", "expira_en", "usado_en"]
    list_select_related = ["puesto", "creado_por"]
    fields = ["puesto", "creado_por", "creado_en", "expira_en", "usado_en", "dispositivo"]
    ordering = ["-creado_en"]

    def has_add_permission(self, request: HttpRequest) -> bool:
        return bool(request.user.has_perm("dispositivos.add_codigoactivacion"))

    @sensitive_variables()
    def add_view(
        self, request: HttpRequest, form_url: str = "", extra_context: dict[str, Any] | None = None
    ) -> HttpResponse:
        """Genera el código y lo muestra en esta misma respuesta, una sola vez."""
        if not self.has_add_permission(request):
            raise PermissionDenied
        contexto: dict[str, Any] = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": "Generar código de activación",
        }
        form = GenerarCodigoForm(request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            try:
                generado = servicios.generar_codigo(
                    form.cleaned_data["puesto"],
                    _actor(request),
                    ip_cliente(request),
                )
            except servicios.PuestoInactivo:
                form.add_error("puesto", "El puesto está inactivo.")
            else:
                contexto |= {"generado": generado}
        contexto["form"] = form
        return TemplateResponse(
            request, "admin/dispositivos/codigoactivacion/generar.html", contexto
        )


@admin.register(Dispositivo)
class DispositivoAdmin(_SoloLectura, _AdminDispositivo):
    list_display = ["nombre", "puesto", "activado_en", "revocado_en"]
    list_select_related = ["puesto"]
    list_filter = [("revocado_en", admin.EmptyFieldListFilter)]
    fields = ["nombre", "puesto", "activado_en", "revocado_en"]
    ordering = ["-activado_en"]
    actions = ["revocar_celulares"]

    def has_revocar_permission(self, request: HttpRequest) -> bool:
        return bool(request.user.has_perm("dispositivos.change_dispositivo"))

    @admin.action(description="Revocar celular", permissions=["revocar"])
    def revocar_celulares(
        self, request: HttpRequest, queryset: QuerySet[Dispositivo]
    ) -> HttpResponse | None:
        celulares = list(queryset.select_related("puesto").order_by("pk"))
        if request.POST.get("confirmar") != "si":
            return TemplateResponse(
                request,
                "admin/dispositivos/confirmar_revocacion.html",
                {
                    **self.admin_site.each_context(request),
                    "title": "¿Revocar estos celulares?",
                    "celulares": celulares,
                },
            )
        actor, ip = _actor(request), ip_cliente(request)
        # Orden fijo: dos administradores a la vez no se bloquean entre sí.
        revocados = sum(servicios.revocar(d, actor, ip) for d in celulares)
        self.message_user(request, f"Celulares revocados: {revocados}.", messages.SUCCESS)
        return None
