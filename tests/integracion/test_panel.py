"""Base del panel del administrador (parte 3): acceso, cabeceras y menú."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.contrib.staticfiles import finders
from django.test import Client
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.panel.menu import MENU
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.models import ContrasenaTemporal
from asistencia.seguridad.sitio import DESPUES_DE_ENTRAR
from tests.integracion.utiles import cliente_verificado, codigo_app

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

PANEL = "/panel/"
ADMIN = f"/{settings.ADMIN_RUTA}"
CLAVE = "contrasena-ficticia-larga"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_panel", password=CLAVE, is_staff=True)


def test_administrador_verificado_entra(jefe: User) -> None:
    r = cliente_verificado(jefe).get(PANEL)
    assert r.status_code == 200
    html = r.content.decode()
    assert "admin_panel" in html and "<h1>Hoy</h1>" in html


@pytest.mark.parametrize("preparar", ["anonimo", "sin_staff", "inactivo"])
def test_quien_no_es_administrador_recibe_404_sin_ruta_del_admin(jefe: User, preparar: str) -> None:
    """No revela la ruta del admin (no debe ser obvia) ni crea una sesión por visita."""
    cliente = Client()
    if preparar == "sin_staff":
        jefe.is_staff = False
        jefe.save()
        cliente.force_login(jefe)
    elif preparar == "inactivo":
        cliente = cliente_verificado(jefe)
        jefe.is_active = False
        jefe.save()
    antes = Session.objects.count()
    r = cliente.get(PANEL)
    assert r.status_code == 404
    assert settings.ADMIN_RUTA not in r.content.decode()
    assert "Location" not in r
    assert Session.objects.count() == antes
    assert DESPUES_DE_ENTRAR not in cliente.session


@pytest.mark.parametrize(
    ("preparar", "destino"),
    [
        ("solo_contrasena", f"{ADMIN}segundo-factor/"),
        ("temporal", f"{ADMIN}contrasena/"),
    ],
)
def test_sin_acceso_completo_se_manda_a_entrar(jefe: User, preparar: str, destino: str) -> None:
    cliente = Client()
    if preparar == "solo_contrasena":
        cliente.force_login(jefe)
    elif preparar == "temporal":
        cliente = cliente_verificado(jefe)
        ContrasenaTemporal.objects.create(
            usuario=jefe,
            hash_emitido=jefe.password,
            vence_en=timezone.now() + timedelta(hours=1),
        )
    r = cliente.get(PANEL)
    assert r.status_code == 302
    assert r["Location"] == destino
    assert "Hoy" not in r.content.decode()


def _con_contrasena(jefe: User) -> tuple[Client, TOTPDevice]:
    app = TOTPDevice.objects.create(user=jefe, name="app", confirmed=True)
    cliente = Client()
    cliente.post(f"{ADMIN}login/", {"username": "admin_panel", "password": CLAVE})
    return cliente, app


def test_al_terminar_de_entrar_vuelve_al_panel(jefe: User) -> None:
    cliente, app = _con_contrasena(jefe)
    assert cliente.get(f"{PANEL}?x=1").status_code == 302
    r = cliente.post(f"{ADMIN}segundo-factor/", {"codigo": codigo_app(app)})
    assert r["Location"] == f"{PANEL}?x=1"
    assert cliente.get(PANEL).status_code == 200
    assert DESPUES_DE_ENTRAR not in cliente.session


def test_visitar_el_panel_no_alarga_la_sesion_pendiente(jefe: User) -> None:
    """Con solo contraseña la sesión dura poco; pedir el panel no la renueva."""
    cliente, _ = _con_contrasena(jefe)
    llave = cliente.session.session_key
    cliente.get(PANEL)
    vence = Session.objects.get(session_key=llave).expire_date
    # Si la sesión se guardara de nuevo, su vencimiento se recalcularía desde ahora.
    for n in range(3):
        assert cliente.get(f"{PANEL}?n={n}").status_code == 302
    assert Session.objects.get(session_key=llave).expire_date == vence
    assert cliente.session[DESPUES_DE_ENTRAR] == PANEL


def test_con_codigo_de_respaldo_no_queda_regreso_pendiente(jefe: User) -> None:
    cliente, _ = _con_contrasena(jefe)
    respaldo = sf.generar_respaldos(jefe, None)[0]
    cliente.get(PANEL)
    r = cliente.post(f"{ADMIN}segundo-factor/", {"codigo": respaldo})
    assert r["Location"] == f"{ADMIN}segundo-factor/configurar/"
    assert DESPUES_DE_ENTRAR not in cliente.session
    assert cliente.get(f"{ADMIN}segundo-factor/")["Location"] == ADMIN


@pytest.mark.parametrize(
    "destino",
    [
        "https://otro.example/",
        "//otro.example/panel/",
        "/panel//otro.example",
        "/panel/\\otro.example",
        "/panel/;//otro.example",
        "/admin/",
    ],
)
def test_el_regreso_solo_va_al_panel(jefe: User, destino: str) -> None:
    app = TOTPDevice.objects.create(user=jefe, name="app", confirmed=True)
    cliente = Client()
    cliente.post(f"{ADMIN}login/", {"username": "admin_panel", "password": CLAVE})
    sesion = cliente.session
    sesion[DESPUES_DE_ENTRAR] = destino
    sesion.save()
    r = cliente.post(f"{ADMIN}segundo-factor/", {"codigo": codigo_app(app)})
    assert r["Location"] == ADMIN


def test_sin_regreso_va_al_admin_como_antes(jefe: User) -> None:
    app = TOTPDevice.objects.create(user=jefe, name="app", confirmed=True)
    cliente = Client()
    cliente.post(f"{ADMIN}login/", {"username": "admin_panel", "password": CLAVE})
    assert cliente.post(f"{ADMIN}segundo-factor/", {"codigo": codigo_app(app)})["Location"] == ADMIN


@pytest.mark.parametrize("ruta", [PANEL, f"{PANEL}no-existe/"])
def test_cabeceras_estrictas_incluso_en_404(jefe: User, ruta: str) -> None:
    r = cliente_verificado(jefe).get(ruta)
    csp = r["Content-Security-Policy"]
    assert "default-src 'none'" in csp and "script-src 'self'" in csp
    assert "'unsafe-inline'" not in csp
    assert "frame-ancestors 'none'" in csp
    assert "no-store" in r["Cache-Control"]
    assert "geolocation=()" in r["Permissions-Policy"]


def test_las_cabeceras_del_panel_solo_en_panel_y_admin(jefe: User) -> None:
    cliente = cliente_verificado(jefe)
    panel = cliente.get(PANEL)["Content-Security-Policy"]
    # El admin lleva las mismas que el panel (no tiene nada incrustado).
    assert cliente.get(ADMIN)["Content-Security-Policy"] == panel
    # El celular conserva las suyas: no se le aplican las del panel.
    celular = Client().get("/celular/activar/")
    assert celular["Content-Security-Policy"] != panel
    assert "geolocation=(self)" in celular["Permissions-Policy"]


def test_solo_get(jefe: User) -> None:
    assert cliente_verificado(jefe).post(PANEL).status_code == 405


def test_sin_codigo_incrustado(jefe: User) -> None:
    """La CSP no permite scripts ni estilos incrustados: la página no debe tenerlos."""
    html = cliente_verificado(jefe).get(PANEL).content.decode()
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)
    assert "<style" not in html and " style=" not in html
    assert not re.search(r"\son[a-z]+=", html)
    for recurso in re.findall(r'(?:src|href)="/static/([^"]+)"', html):
        assert finders.find(recurso), recurso


def test_menu_completo_y_pendientes_sin_enlace(jefe: User) -> None:
    html = cliente_verificado(jefe).get(PANEL).content.decode()
    for s in MENU:
        assert s.texto in html
    assert html.count('aria-current="page"') == 1
    assert html.count("Próximamente") == sum(1 for s in MENU if s.ruta is None)


def test_salir_es_post_con_csrf(jefe: User) -> None:
    cliente = cliente_verificado(jefe)
    cliente_csrf = Client(enforce_csrf_checks=True)
    cliente_csrf.cookies = cliente.cookies
    assert cliente_csrf.post(f"{ADMIN}logout/").status_code == 403
    html = cliente.get(PANEL).content.decode()
    assert re.search(
        r'<form method="post" action="/[^"]*logout/">\s*'
        r'<input type="hidden" name="csrfmiddlewaretoken"',
        html,
    )
    cliente.post(f"{ADMIN}logout/")
    assert cliente.get(PANEL).status_code == 404
