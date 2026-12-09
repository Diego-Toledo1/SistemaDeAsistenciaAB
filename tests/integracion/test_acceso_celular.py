"""Pantallas del celular: activación por HTTP, cookie y acceso denegado por defecto."""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import resolve
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import CodigoActivacion, Dispositivo

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.integracion,
    pytest.mark.urls("tests.integracion.urls_prueba"),
]

ACTIVAR = "/celular/activar/"
COOKIE = "asistencia_celular"


@pytest.fixture
def codigo(puesto: Puesto, admin: User) -> str:
    return servicios.generar_codigo(puesto, admin).codigo


@pytest.fixture
def activado(puesto: Puesto, admin: User) -> servicios.CelularActivado:
    return servicios.activar(servicios.generar_codigo(puesto, admin).codigo)


def _codigo_vencido(usado: CodigoActivacion) -> str:
    generado = servicios.generar_codigo(usado.puesto, usado.creado_por)
    antes = timezone.now() - timedelta(hours=1)
    CodigoActivacion.objects.filter(pk=generado.registro.pk).update(
        creado_en=antes, expira_en=antes + timedelta(minutes=15)
    )
    return generado.codigo


def _con_token(token: str) -> Client:
    cliente = Client()
    cliente.cookies[COOKIE] = token
    return cliente


@pytest.mark.parametrize("ruta", ["/celular/", "/celular/otra/"])
@pytest.mark.parametrize("token", [None, "", "inventado"])
def test_pagina_sin_celular_lleva_a_activar(db: None, ruta: str, token: str | None) -> None:
    cliente = Client() if token is None else _con_token(token)
    r = cliente.get(ruta)
    assert (r.status_code, r["Location"]) == (302, ACTIVAR)
    assert "no-store" in r["Cache-Control"]


@pytest.mark.parametrize("metodo", ["get", "post", "head", "options"])
def test_json_sin_celular_401_sin_detalles(db: None, metodo: str) -> None:
    r = getattr(Client(), metodo)("/celular/api/quien/")
    assert r.status_code == 401
    if metodo != "head":
        assert r.json() == {"error": "no_autorizado"}


def test_activar_por_http(codigo: str) -> None:
    cliente = Client()
    assert cliente.get(ACTIVAR).status_code == 200
    r = cliente.post(ACTIVAR, {"codigo": codigo})
    assert (r.status_code, r["Location"]) == (302, "/celular/")
    c = r.cookies[COOKIE]
    assert c["httponly"] and c["secure"]
    assert (c["samesite"], c["path"], c["domain"]) == ("Strict", "/celular/", "")
    assert c["max-age"] == 400 * 24 * 3600
    d = Dispositivo.objects.get()
    assert cliente.get("/celular/api/quien/").json() == {"celular": str(d.pk)}


def test_inicio_renueva_la_misma_cookie(activado: servicios.CelularActivado) -> None:
    r = _con_token(activado.token).get("/celular/")
    assert r.status_code == 200
    assert r.cookies[COOKIE].value == activado.token
    assert "no-store" in r["Cache-Control"]


def test_codigo_rechazado_no_da_cookie_ni_detalles(
    codigo: str, caplog: pytest.LogCaptureFixture
) -> None:
    Client().post(ACTIVAR, {"codigo": codigo})
    vencido = _codigo_vencido(CodigoActivacion.objects.get())
    cuerpos = set()
    with caplog.at_level(logging.WARNING):
        for malo in (codigo, vencido, "22222222", "", "x" * 500):
            r = Client().post(ACTIVAR, {"codigo": malo})
            assert r.status_code == 400
            assert COOKIE not in r.cookies
            assert codigo not in r.content.decode()
            cuerpos.add(r.content.decode().split("<form")[0])
    assert len(cuerpos) == 1  # mismo mensaje para usado, vencido, inexistente y mal escrito
    assert codigo not in caplog.text


def test_celular_ya_activado_no_gasta_otro_codigo(
    activado: servicios.CelularActivado, codigo: str
) -> None:
    r = _con_token(activado.token).post(ACTIVAR, {"codigo": codigo})
    assert (r.status_code, r["Location"]) == (302, "/celular/")
    assert CodigoActivacion.objects.filter(usado_en__isnull=True).count() == 1


def test_revocado_pierde_el_acceso_de_inmediato(
    activado: servicios.CelularActivado, admin: User
) -> None:
    cliente = _con_token(activado.token)
    assert cliente.get("/celular/api/quien/").status_code == 200
    servicios.revocar(activado.dispositivo.pk, "Celular perdido", admin)
    assert cliente.get("/celular/api/quien/").status_code == 401
    assert cliente.get("/celular/")["Location"] == ACTIVAR


def test_activar_exige_csrf(codigo: str) -> None:
    r = Client(enforce_csrf_checks=True).post(ACTIVAR, {"codigo": codigo})
    assert r.status_code == 403
    assert CodigoActivacion.objects.get().usado_en is None


def test_sesion_de_administrador_no_abre_el_celular(admin: User) -> None:
    cliente = Client()
    cliente.force_login(admin)
    assert cliente.get("/celular/api/quien/").status_code == 401


@pytest.mark.urls("config.urls")
def test_rutas_reales_protegidas(db: None) -> None:
    assert resolve("/celular/").namespaces == ["celular"]
    assert Client().get("/celular/")["Location"] == ACTIVAR


def test_limite_de_activacion_por_ip(codigo: str) -> None:
    for _ in range(10):
        assert Client().post(ACTIVAR, {"codigo": "22222222"}).status_code == 400
    # Bloqueada, aunque el código sea bueno; otra IP no se ve afectada.
    assert Client().post(ACTIVAR, {"codigo": codigo}).status_code == 429
    assert CodigoActivacion.objects.get().usado_en is None
    b = Bitacora.objects.get(accion="ACCESO_BLOQUEADO")
    assert (b.ip, b.detalle) == ("127.0.0.1", {"ambito": "activacion"})
    assert Client(REMOTE_ADDR="10.0.0.8").post(ACTIVAR, {"codigo": codigo}).status_code == 302


def test_x_forwarded_for_falso_no_evita_el_limite(db: None) -> None:
    for i in range(10):
        Client().post(ACTIVAR, {"codigo": "22222222"}, HTTP_X_FORWARDED_FOR=f"10.1.1.{i}")
    r = Client().post(ACTIVAR, {"codigo": "22222222"}, HTTP_X_FORWARDED_FOR="10.1.1.99")
    assert r.status_code == 429


def test_puesto_inactivo_pierde_el_acceso(activado: servicios.CelularActivado) -> None:
    Puesto.objects.update(activo=False)
    assert _con_token(activado.token).get("/celular/api/quien/").status_code == 401
