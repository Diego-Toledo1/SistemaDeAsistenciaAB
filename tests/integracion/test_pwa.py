"""Instalación, página sin conexión y cabeceras de seguridad (P-015, partes 5 y 6)."""

from __future__ import annotations

import json
import re
import struct
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import Client

from asistencia.catalogos.models import Puesto
from asistencia.celular import pwa
from asistencia.celular.acceso import COOKIE_CELULAR
from asistencia.dispositivos import servicios

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

PUBLICAS = [
    "/celular/manifest.webmanifest",
    "/celular/sw.js",
    "/celular/sin-conexion/",
    "/celular/no-disponible/",
]


@pytest.fixture
def cliente(puesto: Puesto, admin: User) -> Client:
    c = Client()
    activado = servicios.activar(servicios.generar_codigo(puesto, admin).codigo)
    c.cookies[COOKIE_CELULAR] = activado.token
    return c


@pytest.fixture(autouse=True)
def version_limpia() -> Iterator[None]:
    yield
    pwa.version.cache_clear()


def test_manifiesto(db: None) -> None:
    r = Client().get(PUBLICAS[0])
    assert r.status_code == 200
    assert r["Content-Type"] == "application/manifest+json"
    d = json.loads(r.content)
    assert (d["short_name"], d["display"]) == ("Asistencia A&B", "standalone")
    assert d["start_url"] == d["scope"] == "/celular/"
    assert {i["sizes"] for i in d["icons"]} == {"192x192", "512x512"}
    assert {i["purpose"] for i in d["icons"]} == {"any", "maskable"}
    for icono in d["icons"]:
        ruta = finders.find(icono["src"].removeprefix("/static/"))
        assert isinstance(ruta, str)
        ancho, alto = struct.unpack(">II", Path(ruta).read_bytes()[16:24])
        assert f"{ancho}x{alto}" == icono["sizes"]


def test_trabajador_solo_guarda_la_pagina_sin_conexion(db: None) -> None:
    r = Client().get(PUBLICAS[1])
    assert r.status_code == 200
    assert r["Content-Type"] == "text/javascript"
    js = r.content.decode()
    lista = re.search(r"const ARCHIVOS = \[(.*?)\];", js)
    assert lista is not None
    rutas = [x.strip().strip('"').replace("\\u002D", "-") for x in lista.group(1).split(",")]
    assert rutas == [
        "PAGINA",
        "NO_DISPONIBLE",
        "/static/celular/celular.css",
        "/static/celular/sin-conexion.js",
    ]
    assert "cache.put" not in js and js.count("addAll") == 1
    assert pwa.version() in js


def test_la_version_cambia_con_el_contenido(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original = pwa.version()
    for carpeta, nombres in (
        ("static/celular", pwa._ARCHIVOS),
        ("templates/celular", pwa._PLANTILLAS),
        (".", ("pwa.py",)),
    ):
        (tmp_path / carpeta).mkdir(parents=True, exist_ok=True)
        for nombre in nombres:
            contenido = (pwa._AQUI / carpeta / nombre).read_bytes()
            (tmp_path / carpeta / nombre).write_bytes(contenido)
    monkeypatch.setattr(pwa, "_AQUI", tmp_path)
    for carpeta, nombre in (
        ("static/celular", "celular.css"),
        ("templates/celular", "sin_conexion.html"),
        (".", "pwa.py"),
    ):
        pwa.version.cache_clear()
        assert pwa.version() == original
        archivo = tmp_path / carpeta / nombre
        antes = archivo.read_bytes()
        archivo.write_bytes(antes + b" ")
        pwa.version.cache_clear()
        assert pwa.version() != original
        archivo.write_bytes(antes)


def test_lo_publico_no_depende_del_celular_ni_lleva_datos(cliente: Client, puesto: Puesto) -> None:
    for ruta in PUBLICAS:
        anonima, activada = Client().get(ruta), cliente.get(ruta)
        assert anonima.status_code == 200
        assert anonima.content == activada.content
        assert puesto.nombre not in activada.content.decode()
        assert not activada.cookies
        assert Client().post(ruta).status_code == 405


def _csp(valor: str) -> dict[str, str]:
    return {d.split()[0]: " ".join(d.split()[1:]) for d in valor.split("; ")}


@pytest.mark.parametrize(
    ("ruta", "estado"),
    [
        ("/celular/", 302),
        ("/celular/activar/", 200),
        ("/celular/api/identificar/", 401),
        ("/celular/no-existe/", 404),
        *[(r, 200) for r in PUBLICAS],
    ],
)
def test_cabeceras_de_seguridad(db: None, ruta: str, estado: int) -> None:
    r = Client().get(ruta)
    assert r.status_code == estado
    csp = _csp(r["Content-Security-Policy"])
    assert csp["default-src"] == "'none'"
    assert csp["script-src"] == csp["style-src"] == csp["connect-src"] == "'self'"
    assert csp["base-uri"] == csp["frame-ancestors"] == "'none'"
    assert csp["form-action"] == "'self'"
    assert "unsafe" not in r["Content-Security-Policy"] and "*" not in r["Content-Security-Policy"]
    permisos = r["Permissions-Policy"]
    assert "geolocation=(self)" in permisos
    assert all(f"{p}=()" in permisos for p in ("camera", "microphone", "payment", "usb"))
    assert "no-store" in r["Cache-Control"]
    assert r["X-Content-Type-Options"] == "nosniff"
    assert r["X-Frame-Options"] == "DENY"
    assert r["Referrer-Policy"] == "same-origin"


def test_cabeceras_con_celular_y_en_rechazo_csrf(cliente: Client) -> None:
    assert "Content-Security-Policy" in cliente.get("/celular/")
    estricto = Client(enforce_csrf_checks=True)
    r = estricto.post("/celular/activar/", {"codigo": "x"})
    assert r.status_code == 403
    assert "Content-Security-Policy" in r


def test_el_admin_no_hereda_las_cabeceras_del_celular(db: None) -> None:
    from django.conf import settings

    r = Client().get(f"/{settings.ADMIN_RUTA}login/")
    # Lleva las del panel: sin permiso de ubicación ni manifiesto de la app.
    assert "manifest-src" not in r["Content-Security-Policy"]
    assert "worker-src" not in r["Content-Security-Policy"]
    assert "geolocation=()" in r["Permissions-Policy"]


def test_cabeceras_en_un_error_interno(cliente: Client) -> None:
    cliente.raise_request_exception = False
    with patch("asistencia.celular.views.render", side_effect=RuntimeError("fallo")):
        r = cliente.get("/celular/")
    assert r.status_code == 500
    assert "Content-Security-Policy" in r and "no-store" in r["Cache-Control"]
    assert "fallo" not in r.content.decode()
