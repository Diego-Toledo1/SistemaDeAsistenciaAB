"""El admin (entrar, segundo factor, contraseña) con las cabeceras estrictas del panel."""

from __future__ import annotations

import re

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.seguridad.models import AppCodigos
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

ADMIN = "/administracion/"
CLAVE_FICTICIA = "contrasena-ficticia-larga"
CSP_ESPERADA = "default-src 'none'; script-src 'self'; style-src 'self'"


def _paginas(db: None) -> list[tuple[str, Client]]:
    root = User.objects.create_superuser(username="root_cab", password=CLAVE_FICTICIA)
    verificado = cliente_verificado(root)
    pendiente = User.objects.create_superuser(username="root_pend", password=CLAVE_FICTICIA)
    con_contrasena = Client()
    con_contrasena.force_login(pendiente)
    AppCodigos.objects.create(user=pendiente, name="app", confirmed=True)
    sin_app = User.objects.create_superuser(username="root_sin", password=CLAVE_FICTICIA)
    configurando = Client()
    configurando.force_login(sin_app)
    return [
        (f"{ADMIN}login/", Client()),
        (ADMIN, verificado),
        (f"{ADMIN}password_change/", verificado),
        (f"{ADMIN}segundo-factor/respaldo/", verificado),
        (f"{ADMIN}segundo-factor/", con_contrasena),
        (f"{ADMIN}segundo-factor/configurar/", configurando),
        (f"{ADMIN}no-existe/", Client()),
    ]


def test_cabeceras_estrictas_y_nada_en_linea(db: None) -> None:
    for url, cliente in _paginas(db):
        r = cliente.get(url)
        assert r["Content-Security-Policy"].startswith(CSP_ESPERADA), url
        assert "frame-ancestors 'none'" in r["Content-Security-Policy"]
        assert "no-store" in r["Cache-Control"], url
        assert r["Cross-Origin-Opener-Policy"] == "same-origin"
        if r.status_code != 200:
            continue
        html = r.content.decode()
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), url
        assert not re.search(r"\sstyle=\"", html), url
        assert not re.search(r"\son[a-z]+=\"", html), url
        assert "<style" not in html, url
        assert "seguridad/enviar-una-vez.js" in html, url


def test_la_clave_y_los_codigos_usan_la_clase(db: None) -> None:
    sin_app = User.objects.create_superuser(username="root_sin", password=CLAVE_FICTICIA)
    cliente = Client()
    cliente.force_login(sin_app)
    html = cliente.get(f"{ADMIN}segundo-factor/configurar/").content.decode()
    assert 'class="clave-grande"' in html
