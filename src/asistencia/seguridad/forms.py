from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables

from asistencia.comun.ip import ip_cliente
from asistencia.seguridad import cuentas, limites
from asistencia.seguridad.limites import Intento

if TYPE_CHECKING:
    _FormContrasena = SetPasswordForm[User]
else:  # solo es genérico para el verificador de tipos
    _FormContrasena = SetPasswordForm

logger = logging.getLogger(__name__)


class EntradaAdminForm(AdminAuthenticationForm):
    def confirm_login_allowed(self, user: User) -> None:
        super().confirm_login_allowed(user)
        try:
            cuentas.canjear_temporal(user, ip_cliente(self.request) if self.request else None)
        except (cuentas.TemporalInvalida, cuentas.ContrasenaCambiada):
            raise ValidationError(
                "La contraseña temporal venció o ya se usó. Pide otra al responsable del sistema.",
                code="temporal",
            ) from None

    @sensitive_variables()
    def clean(self) -> dict[str, Any]:
        usuario = self.cleaned_data.get("username")
        if not usuario or not self.cleaned_data.get("password"):
            return super().clean()
        clave = usuario.casefold()
        ip = ip_cliente(self.request) if self.request else None
        intento = limites.intentar("admin_password", clave)
        if intento is Intento.BLOQUEADO:
            raise ValidationError(limites.mensaje_bloqueo("admin_password"), code="bloqueado")
        try:
            datos = super().clean()
        except ValidationError:
            # El nombre escrito no se registra: alguien pudo teclear ahí su contraseña.
            cuenta = User.objects.filter(username__iexact=usuario).first()
            logger.warning(
                "Contraseña de administrador rechazada (cuenta=%s, ip=%s)",
                cuenta.pk if cuenta else None,
                ip,
            )
            if intento is Intento.ULTIMO:
                limites.auditar_bloqueo("admin_password", cuenta, ip)
            raise
        logger.info(
            "Contraseña de administrador aceptada, falta el segundo factor (cuenta=%s, ip=%s)",
            self.get_user().pk,
            ip,
        )
        limites.limpiar("admin_password", clave)
        return datos


class ContrasenaPropiaForm(_FormContrasena):
    """La primera contraseña propia, después de entrar con la temporal."""

    @sensitive_variables()
    def clean_new_password1(self) -> str:
        clave: str = self.cleaned_data["new_password1"]
        if self.user.check_password(clave):
            raise ValidationError("Debe ser distinta de la contraseña temporal.", code="igual")
        return clave


class CodigoForm(forms.Form):
    codigo = forms.CharField(
        label="Código",
        max_length=20,
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "autofocus": True}),
    )


class CodigoActualForm(forms.Form):
    """Código vigente, para cambiar la app o los respaldos con la sesión abierta (D-039)."""

    codigo_actual = forms.CharField(
        label="Código actual (de tu app o de respaldo)",
        max_length=20,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
