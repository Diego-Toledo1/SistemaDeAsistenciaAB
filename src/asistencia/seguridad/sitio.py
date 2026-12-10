"""Admin de Django con segundo factor obligatorio (D-034).

Con solo la contraseña la sesión no tiene permiso en ninguna página del admin:
únicamente puede pasar o configurar el segundo factor.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial, wraps
from typing import Any

import django_otp
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.forms import AdminPasswordChangeForm
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.views import PasswordChangeView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import URLPattern, URLResolver, path
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from asistencia.auditoria.models import Bitacora
from asistencia.comun.ip import ip_cliente
from asistencia.seguridad import cuentas, limites
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.forms import (
    CodigoActualForm,
    CodigoForm,
    ContrasenaPropiaForm,
    EntradaAdminForm,
)
from asistencia.seguridad.limites import Intento
from asistencia.seguridad.models import AppCodigos

logger = logging.getLogger(__name__)

_APP_PENDIENTE = "app_pendiente"
# Página del panel a la que se vuelve al terminar de entrar (solo rutas del panel).
DESPUES_DE_ENTRAR = "despues_de_entrar"
_PREFIJO_PANEL = "/panel/"


def _destino(request: HttpRequest) -> HttpResponse:
    """Al panel, si de ahí se vino; si no, al índice del admin."""
    destino = request.session.pop(DESPUES_DE_ENTRAR, None)
    if (
        isinstance(destino, str)
        and destino.startswith(_PREFIJO_PANEL)
        and "//" not in destino
        and "\\" not in destino
    ):
        return redirect(destino)
    return redirect("admin:index")


def verificado(request: HttpRequest) -> bool:
    return getattr(request.user, "otp_device", None) is not None


def _app_de_sesion(request: HttpRequest) -> int | None:
    app = getattr(request.user, "otp_device", None)
    return app.pk if app is not None else None


def _acortar_si_pendiente(request: HttpRequest) -> None:
    """Con contraseña y sin segundo factor la sesión dura poco; no se prolonga."""
    segundos = settings.ADMIN_2FA_PENDIENTE_MINUTOS * 60
    if (
        django_otp.DEVICE_ID_SESSION_KEY not in request.session
        and request.session.get_expiry_age() > segundos
    ):
        request.session.set_expiry(segundos)


_Vista = Callable[[Any, HttpRequest, User], HttpResponse]


def _con_contrasena(
    vista: _Vista, *, con_temporal: bool = False
) -> Callable[[Any, HttpRequest], HttpResponse]:
    """Exige sesión de administrador (contraseña ya comprobada)."""

    @wraps(vista)
    def envoltura(sitio: Any, request: HttpRequest) -> HttpResponse:
        usuario = request.user
        if not isinstance(usuario, User) or not (usuario.is_active and usuario.is_staff):
            return redirect("admin:login")
        if not verificado(request):
            _acortar_si_pendiente(request)
        if not con_temporal and cuentas.temporal_pendiente(usuario):
            return redirect("admin:contrasena_propia")
        return vista(sitio, request, usuario)

    decorada: Callable[[Any, HttpRequest], HttpResponse] = envoltura
    for decorador in (
        require_http_methods(["GET", "POST"]),
        sensitive_post_parameters("codigo", "codigo_actual", "new_password1", "new_password2"),
        csrf_protect,
        never_cache,
    ):
        decorada = method_decorator(decorador)(decorada)
    return decorada


class SitioAdmin(admin.AdminSite):
    site_header = "Registro de asistencia A&B"
    site_title = "Asistencia A&B"
    login_form = EntradaAdminForm

    def has_permission(self, request: HttpRequest) -> bool:
        return (
            super().has_permission(request)
            and verificado(request)
            and isinstance(request.user, User)
            and not cuentas.temporal_pendiente(request.user)
        )

    def login(
        self, request: HttpRequest, extra_context: dict[str, Any] | None = None
    ) -> HttpResponse:
        if request.method == "GET" and super().has_permission(request) and not verificado(request):
            return redirect("admin:segundo_factor")
        respuesta = super().login(request, extra_context)
        if request.user.is_authenticated:
            _acortar_si_pendiente(request)
        return respuesta

    @method_decorator(never_cache)
    @method_decorator(csrf_protect)
    def salir(self, request: HttpRequest) -> HttpResponse:
        """Cerrar sesión también con el segundo factor pendiente."""
        return self.logout(request)

    def get_urls(self) -> list[URLResolver | URLPattern]:
        propias: list[URLResolver | URLPattern] = [
            # Antes que la de Django, que exige el segundo factor para salir.
            path("logout/", self.salir, name="logout"),
            path("contrasena/", self.contrasena, name="contrasena_propia"),
            path("segundo-factor/", self.verificar, name="segundo_factor"),
            path("segundo-factor/configurar/", self.configurar, name="segundo_factor_configurar"),
            path("segundo-factor/respaldo/", self.respaldo, name="segundo_factor_respaldo"),
        ]
        return propias + super().get_urls()

    def _pagina(
        self, request: HttpRequest, plantilla: str, estado: int = 200, **contexto: Any
    ) -> HttpResponse:
        return TemplateResponse(
            request,
            f"admin/segundo_factor/{plantilla}.html",
            {
                **self.each_context(request),
                "title": "Segundo factor",
                "pendiente": not verificado(request),
                # Sin segundo factor no se muestra el menú del admin.
                **(
                    {}
                    if verificado(request)
                    else {"available_apps": [], "is_nav_sidebar_enabled": False}
                ),
                **contexto,
            },
            status=estado,
        )

    def _abrir_sesion(
        self, request: HttpRequest, usuario: User, app: AppCodigos, ip: str | None
    ) -> None:
        request.session.pop(_APP_PENDIENTE, None)
        request.session.set_expiry(None)
        request.session.cycle_key()
        django_otp.login(request, app)
        Bitacora.objects.create(actor=usuario, accion="ACCESO_ADMIN", ip=ip)

    def _cuenta_cambio(self, request: HttpRequest) -> HttpResponse:
        logout(request)
        messages.error(request, "La contraseña de la cuenta cambió. Vuelve a entrar.")
        return redirect("admin:login")

    @method_decorator(sensitive_variables())
    def _guardar_contrasena(
        self, request: HttpRequest, usuario: User, clave: str, *, desde_temporal: bool
    ) -> HttpResponse | None:
        """``None`` si se guardó; si no, la respuesta que cierra esta sesión."""
        try:
            actual = cuentas.guardar_contrasena(
                usuario, clave, ip_cliente(request), desde_temporal=desde_temporal
            )
        except cuentas.ContrasenaCambiada:
            return self._cuenta_cambio(request)
        update_session_auth_hash(request, actual)
        return None

    @method_decorator(sensitive_variables())
    @partial(_con_contrasena, con_temporal=True)
    def contrasena(self, request: HttpRequest, usuario: User) -> HttpResponse:
        """Contraseña propia obligatoria después de entrar con la temporal (D-041)."""
        if not cuentas.temporal_pendiente(usuario):
            return redirect("admin:segundo_factor")
        form = ContrasenaPropiaForm(usuario, request.POST if request.method == "POST" else None)
        if not form.is_valid():
            return self._pagina(request, "contrasena", title="Tu contraseña", form=form)
        clave = form.cleaned_data["new_password1"]
        rechazo = self._guardar_contrasena(request, usuario, clave, desde_temporal=True)
        return rechazo or redirect("admin:segundo_factor")

    def password_change(
        self, request: HttpRequest, extra_context: dict[str, Any] | None = None
    ) -> Any:
        """Como el de Django, pero auditado."""
        sitio = self
        usuario = request.user
        if request.method == "POST" and isinstance(usuario, User):
            intento = limites.intentar("admin_cambio", str(usuario.pk))
            if intento is Intento.BLOQUEADO:
                messages.error(request, limites.mensaje_bloqueo("admin_cambio"))
                return redirect("admin:password_change")

        class Vista(PasswordChangeView):
            @method_decorator(sensitive_variables())
            def form_valid(self, form: Any) -> HttpResponse:
                clave = form.cleaned_data["new_password1"]
                limites.limpiar("admin_cambio", str(form.user.pk))
                rechazo = sitio._guardar_contrasena(
                    self.request, form.user, clave, desde_temporal=False
                )
                return rechazo or redirect("admin:password_change_done")

            def form_invalid(self, form: Any) -> HttpResponse:
                clave = str(form.user.pk)
                if "old_password" not in form.errors:
                    limites.devolver("admin_cambio", clave)
                else:
                    ip = ip_cliente(self.request)
                    logger.warning(
                        "Contraseña actual rechazada al cambiarla (cuenta=%s, ip=%s)", clave, ip
                    )
                return super().form_invalid(form)

        vista: Callable[[HttpRequest], Any] = Vista.as_view(
            form_class=AdminPasswordChangeForm,
            extra_context={**self.each_context(request), **(extra_context or {})},
        )
        return vista(request)

    @method_decorator(sensitive_variables())
    @_con_contrasena
    def verificar(self, request: HttpRequest, usuario: User) -> HttpResponse:
        if verificado(request):
            return _destino(request)
        app = sf.app_de(usuario)
        if app is None:
            return redirect("admin:segundo_factor_configurar")
        if request.method != "POST":
            return self._pagina(request, "verificar", form=CodigoForm())
        form = CodigoForm(request.POST)
        if not form.is_valid():
            return self._pagina(request, "verificar", form=CodigoForm(), error=sf.CODIGO_INCORRECTO)
        ip = ip_cliente(request)
        c = sf.comprobar(usuario, app, form.cleaned_data["codigo"], ip)
        if not c.correcto:
            return self._pagina(
                request, "verificar", c.estado_http, form=CodigoForm(), error=c.error
            )
        self._abrir_sesion(request, usuario, app, ip)
        if c.resultado is sf.Resultado.APP:
            return _destino(request)
        # Con código de respaldo se sigue a configurar la app: no se vuelve al panel.
        request.session.pop(DESPUES_DE_ENTRAR, None)
        quedan = sf.respaldos_restantes(usuario)
        messages.warning(
            request,
            f"Entraste con un código de respaldo (quedan {quedan}). Si perdiste tu celular, "
            "configura aquí la app en el nuevo.",
        )
        return redirect("admin:segundo_factor_configurar")

    @method_decorator(sensitive_variables())
    @_con_contrasena
    def configurar(self, request: HttpRequest, usuario: User) -> HttpResponse:
        vigente = sf.app_de(usuario) if verificado(request) else None
        if vigente is None and sf.app_de(usuario) is not None:
            return redirect("admin:segundo_factor")
        # La clave pendiente va ligada a esta sesión: nadie más que conozca la
        # contraseña puede ver la clave que este usuario está por confirmar.
        pendiente = request.session.get(_APP_PENDIENTE)
        app = AppCodigos.objects.filter(pk=pendiente, user=usuario, confirmed=False).first()
        if app is not None and not sf.legible(app):  # se cambió la llave: otra clave
            app.delete()
            app = None
        if app is None:
            app = AppCodigos.objects.create(user=usuario, name="app", confirmed=False)
            request.session[_APP_PENDIENTE] = app.pk
        datos = {
            "clave": sf.clave_legible(app),
            "enlace": app.config_url,
            "form": CodigoForm(),
            "form_actual": CodigoActualForm() if vigente else None,
        }
        form, actual = CodigoForm(request.POST), CodigoActualForm(request.POST)
        if request.method != "POST" or pendiente != app.pk:
            return self._pagina(request, "configurar", **datos)
        if not form.is_valid() or (vigente and not actual.is_valid()):
            return self._pagina(request, "configurar", **datos, error=sf.CODIGO_INCORRECTO)
        ip = ip_cliente(request)
        # Primero el de la app nueva: si está mal, no se gasta un código de respaldo.
        c = sf.comprobar_alta(usuario, app, form.cleaned_data["codigo"], ip)
        if c.correcto and vigente:
            c = sf.comprobar(usuario, vigente, actual.cleaned_data["codigo_actual"], ip)
        if not c.correcto:
            return self._pagina(request, "configurar", c.estado_http, **datos, error=c.error)
        try:
            codigos = sf.confirmar_app(usuario, app, app_de_sesion=_app_de_sesion(request), ip=ip)
        except cuentas.ContrasenaCambiada:
            return self._cuenta_cambio(request)
        except sf.YaConfigurado:
            messages.error(request, "La app no se cambió: otra sesión la configuró antes.")
            return redirect("admin:segundo_factor")
        self._abrir_sesion(request, usuario, app, ip)
        request.session.pop(DESPUES_DE_ENTRAR, None)
        return self._pagina(request, "respaldo", codigos=codigos)

    @method_decorator(sensitive_variables())
    @_con_contrasena
    def respaldo(self, request: HttpRequest, usuario: User) -> HttpResponse:
        if not verificado(request):
            return redirect("admin:segundo_factor")
        datos: dict[str, Any] = {
            "quedan": sf.respaldos_restantes(usuario),
            "form": CodigoActualForm(),
        }
        if request.method != "POST":
            return self._pagina(request, "respaldo", **datos)
        form = CodigoActualForm(request.POST)
        if not form.is_valid():
            return self._pagina(request, "respaldo", **datos, error=sf.CODIGO_INCORRECTO)
        ip = ip_cliente(request)
        app = sf.app_de(usuario)
        if app is None:
            return redirect("admin:segundo_factor")
        c = sf.comprobar(usuario, app, form.cleaned_data["codigo_actual"], ip)
        if not c.correcto:
            return self._pagina(request, "respaldo", c.estado_http, **datos, error=c.error)
        try:
            codigos = sf.generar_respaldos(usuario, ip)
        except cuentas.ContrasenaCambiada:
            return self._cuenta_cambio(request)
        return self._pagina(request, "respaldo", codigos=codigos)
