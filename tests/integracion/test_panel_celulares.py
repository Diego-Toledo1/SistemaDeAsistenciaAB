"""Panel, Celulares (D-127): código de activación, suspender, reactivar y revocar."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime
from importlib import import_module
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib import admin as admin_django
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import (
    CodigoActivacion,
    Dispositivo,
    MovimientoCelular,
    TipoMovimientoCelular,
)
from asistencia.personal.empleados import DatosInvalidos
from asistencia.registros.models import Checada
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/celulares/"
CODIGO = "/panel/celulares/codigo/"
MOTIVO = "Se queda en la oficina esta semana"
COOKIE = "asistencia_celular"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_celulares", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def activado(puesto: Puesto, jefe: User) -> servicios.CelularActivado:
    return servicios.activar(servicios.generar_codigo(puesto, jefe).codigo)


def _url(d: Dispositivo, accion: str) -> str:
    return f"/panel/celulares/{d.pk}/{accion}/"


def _celular(token: str) -> Client:
    c = Client()
    c.cookies[COOKIE] = token
    return c


# --- Servicio ------------------------------------------------------------------------


def test_suspender_y_reactivar(activado: servicios.CelularActivado, jefe: User) -> None:
    d = activado.dispositivo
    assert servicios.suspender(d.pk, f"  {MOTIVO}  ", jefe, "10.0.0.2")
    assert not servicios.suspender(d.pk, MOTIVO, jefe)  # doble envío
    d.refresh_from_db()
    assert d.suspendido and not d.revocado
    # El token sigue siendo de ese celular: el acceso decide mostrar el aviso.
    assert servicios.celular_de_token(activado.token) == d
    assert servicios.reactivar(d.pk, "Ya regresó al puesto", jefe)
    assert not servicios.reactivar(d.pk, "Ya regresó al puesto", jefe)
    d.refresh_from_db()
    assert not d.suspendido
    movs = list(MovimientoCelular.objects.order_by("creada_en").values_list("tipo", "motivo"))
    assert movs == [
        (TipoMovimientoCelular.SUSPENDIDO, MOTIVO),
        (TipoMovimientoCelular.REACTIVADO, "Ya regresó al puesto"),
    ]
    acciones = list(
        Bitacora.objects.filter(objeto_tipo="Dispositivo")
        .order_by("creada_en")
        .values_list("accion", flat=True)
    )
    assert acciones == ["CELULAR_ACTIVADO", "CELULAR_SUSPENDIDO", "CELULAR_REACTIVADO"]
    assert all(MOTIVO not in str(b.detalle) for b in Bitacora.objects.all())


def test_revocado_no_se_suspende_ni_reactiva(
    activado: servicios.CelularActivado, jefe: User
) -> None:
    d = activado.dispositivo
    servicios.suspender(d.pk, MOTIVO, jefe)
    assert servicios.revocar(d.pk, "Se perdió en el puesto", jefe)  # suspendido sí se revoca
    assert servicios.celular_de_token(activado.token) is None
    for funcion in (servicios.suspender, servicios.reactivar):
        with pytest.raises(DatosInvalidos, match="revocado"):
            funcion(d.pk, MOTIVO, jefe)
    assert not servicios.revocar(d.pk, MOTIVO, jefe)


@pytest.mark.parametrize("motivo", ["", "   ", "123", "a b", "\u2460\u2461\u2462", "x" * 201])
def test_motivo_invalido(activado: servicios.CelularActivado, jefe: User, motivo: str) -> None:
    with pytest.raises(DatosInvalidos) as ex:
        servicios.suspender(activado.dispositivo.pk, motivo, jefe)
    assert ex.value.campo == "motivo"
    activado.dispositivo.refresh_from_db()
    assert not activado.dispositivo.suspendido
    assert not MovimientoCelular.objects.exists()


def test_historial_de_solo_insercion(activado: servicios.CelularActivado, jefe: User) -> None:
    servicios.suspender(activado.dispositivo.pk, MOTIVO, jefe)
    m = MovimientoCelular.objects.get()
    with pytest.raises(RegistroInmutable):
        m.save()
    with pytest.raises(RegistroInmutable):
        MovimientoCelular.objects.update(motivo="Otro motivo")
    with pytest.raises(RegistroInmutable):
        m.delete()


# --- El celular suspendido ---------------------------------------------------------------


def test_celular_suspendido_muestra_el_aviso(
    activado: servicios.CelularActivado, jefe: User
) -> None:
    c = _celular(activado.token)
    servicios.suspender(activado.dispositivo.pk, MOTIVO, jefe)
    for ruta in ("/celular/", "/celular/activar/"):
        r = c.get(ruta)
        html = r.content.decode()
        assert r.status_code == 403, ruta
        assert "Este celular está suspendido" in html and "Pide ayuda a tu supervisor" in html
        assert "Content-Security-Policy" in r and "<button" not in html
    # Activar con un código no gasta el código en un celular solo suspendido.
    codigo = servicios.generar_codigo(activado.dispositivo.puesto, jefe).codigo
    assert c.post("/celular/activar/", {"codigo": codigo}).status_code == 403
    assert CodigoActivacion.objects.filter(usado_en__isnull=True).count() == 1
    r = c.post("/celular/api/identificar/", {"nombre": "Ana"}, content_type="application/json")
    assert (r.status_code, r.json()) == (423, {"error": "suspendido"})
    # La instalación y la página sin conexión siguen.
    assert c.get("/celular/manifest.webmanifest").status_code == 200
    assert c.get("/celular/sin-conexion/").status_code == 200
    servicios.reactivar(activado.dispositivo.pk, "Ya regresó al puesto", jefe)
    assert c.get("/celular/").status_code == 200


def test_aviso_de_suspendido_renueva_la_cookie(
    activado: servicios.CelularActivado, jefe: User
) -> None:
    servicios.suspender(activado.dispositivo.pk, MOTIVO, jefe)
    r = _celular(activado.token).get("/celular/")
    galleta = r.cookies[COOKIE]
    assert galleta.value == activado.token and galleta["httponly"] and galleta["max-age"]


def test_suspender_uno_no_afecta_a_otro(puesto: Puesto, jefe: User) -> None:
    a, b = (servicios.activar(servicios.generar_codigo(puesto, jefe).codigo) for _ in range(2))
    servicios.suspender(a.dispositivo.pk, MOTIVO, jefe)
    assert _celular(a.token).get("/celular/").status_code == 403
    assert _celular(b.token).get("/celular/").status_code == 200


# --- Pantallas ---------------------------------------------------------------------------


def test_exige_administrador(activado: servicios.CelularActivado) -> None:
    anonimo = Client()
    for ruta in (LISTA, CODIGO, _url(activado.dispositivo, "suspender")):
        assert anonimo.get(ruta).status_code == 404
        assert anonimo.post(ruta, {"motivo": MOTIVO, "puesto": "1"}).status_code == 404
    assert not activado.dispositivo.movimientos.exists()
    assert CodigoActivacion.objects.count() == 1


def test_el_admin_de_django_ya_no_expone_celulares() -> None:
    import_module("config.urls")
    assert Dispositivo not in admin_django.site._registry
    assert CodigoActivacion not in admin_django.site._registry


def test_menu_y_lista(cliente: Client, activado: servicios.CelularActivado, puesto: Puesto) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/celulares/"' in html
    assert "Celular 1" in html and "Zona ficticia" in html and puesto.nombre in html
    assert "1 activo y 0 suspendidos" in html and "Ninguna" in html
    assert "Suspender" in html and "Revocar" in html and "Reactivar" not in html


def test_activos_no_cuenta_puestos_inactivos(
    cliente: Client, activado: servicios.CelularActivado, puesto: Puesto
) -> None:
    Puesto.objects.filter(pk=puesto.pk).update(activo=False)
    html = cliente.get(LISTA).content.decode()
    assert "0 activos y 0 suspendidos" in html and "Puesto inactivo" in html
    assert "Celular 1" not in cliente.get(LISTA, {"estado": "activos"}).content.decode()


def test_filtros(cliente: Client, activado: servicios.CelularActivado, jefe: User) -> None:
    servicios.suspender(activado.dispositivo.pk, MOTIVO, jefe)
    assert "Celular 1" not in cliente.get(LISTA, {"estado": "activos"}).content.decode()
    assert "Celular 1" in cliente.get(LISTA, {"estado": "suspendidos"}).content.decode()
    servicios.revocar(activado.dispositivo.pk, MOTIVO, jefe)
    assert "Celular 1" not in cliente.get(LISTA).content.decode()
    assert "Celular 1" in cliente.get(LISTA, {"estado": "revocados"}).content.decode()


@pytest.mark.parametrize(
    "params",
    [
        {"estado": "<script>"},
        {"zona": "abc"},
        {"zona": "\uff11"},
        {"puesto": "-1"},
        {"puesto": "9" * 30},
        {"p": "999"},
    ],
)
def test_filtros_raros(
    cliente: Client, activado: servicios.CelularActivado, params: dict[str, str]
) -> None:
    r = cliente.get(LISTA, params)
    assert r.status_code == 200
    assert "<script>" not in r.content.decode()


def test_codigo_se_muestra_una_sola_vez(cliente: Client, puesto: Puesto, jefe: User) -> None:
    assert cliente.get(CODIGO, {"puesto": puesto.pk}).status_code == 200
    assert not CodigoActivacion.objects.exists()  # GET no crea nada
    r = cliente.post(CODIGO, {"puesto": puesto.pk})
    assert r.status_code == 200 and "no-store" in r["Cache-Control"]
    partes = re.findall(r"<strong>([2-9A-HJ-NP-Z]{4})</strong>", r.content.decode())
    assert len(partes) == 2
    codigo = "".join(partes)
    assert Bitacora.objects.get(accion="CODIGO_ACTIVACION_GENERADO").actor == jefe
    assert codigo not in str(Bitacora.objects.get().detalle)
    # No queda en mensajes, sesión, cookies ni en las demás páginas.
    assert codigo not in str(r.cookies)
    assert all(codigo not in str(s.get_decoded()) for s in Session.objects.all())
    for ruta in (LISTA, CODIGO, "/panel/"):
        html = cliente.get(ruta).content.decode()
        assert partes[0] not in html and partes[1] not in html, ruta
    assert servicios.activar(codigo).dispositivo.puesto == puesto


def test_doble_clic_da_dos_codigos_validos(cliente: Client, puesto: Puesto) -> None:
    """Varios celulares del mismo puesto: cada código sirve para uno."""
    cliente.post(CODIGO, {"puesto": puesto.pk})
    cliente.post(CODIGO, {"puesto": puesto.pk})
    assert CodigoActivacion.objects.filter(usado_en__isnull=True).count() == 2


@pytest.mark.parametrize("valor", ["", "abc", "999999", "\uff11", "1 OR 1=1"])
def test_codigo_con_puesto_raro(cliente: Client, puesto: Puesto, valor: str) -> None:
    r = cliente.post(CODIGO, {"puesto": valor})
    assert r.status_code == 200 and 'role="alert"' in r.content.decode()
    assert not CodigoActivacion.objects.exists()


def test_codigo_puesto_inactivo(cliente: Client, puesto: Puesto) -> None:
    Puesto.objects.filter(pk=puesto.pk).update(activo=False)
    assert puesto.nombre not in cliente.get(CODIGO).content.decode().split("<form")[1]
    r = cliente.post(CODIGO, {"puesto": puesto.pk})
    assert 'role="alert"' in r.content.decode()
    assert not CodigoActivacion.objects.exists()


def test_codigo_exige_csrf(jefe: User, puesto: Puesto) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert c.post(CODIGO, {"puesto": puesto.pk}).status_code == 403
    assert not CodigoActivacion.objects.exists()


def test_suspender_desde_la_pantalla(cliente: Client, activado: servicios.CelularActivado) -> None:
    d = activado.dispositivo
    volver = f"{LISTA}?estado=activos"
    html = cliente.get(_url(d, "suspender"), {"volver": volver}).content.decode()
    assert "El puesto se queda sin celular activo" in html and "Historial del celular" in html
    r = cliente.post(_url(d, "suspender"), {"motivo": "123", "volver": volver})
    assert r.status_code == 200 and 'id="id_motivo-e"' in r.content.decode()
    r = cliente.post(_url(d, "suspender"), {"motivo": MOTIVO, "volver": volver})
    assert (r.status_code, r["Location"]) == (302, volver)
    r = cliente.post(_url(d, "suspender"), {"motivo": MOTIVO, "volver": volver})  # doble envío
    assert r.status_code == 302
    assert MovimientoCelular.objects.count() == 1
    assert "ya estaba suspendido" in cliente.get(LISTA).content.decode()
    html = cliente.get(_url(d, "reactivar")).content.decode()
    assert MOTIVO in html  # el historial muestra el motivo al administrador


@pytest.mark.parametrize(
    "volver", ["https://otro.example/", "//otro.example/panel/celulares/", "/panel/", "/\\otro"]
)
def test_volver_solo_a_la_lista(
    cliente: Client, activado: servicios.CelularActivado, volver: str
) -> None:
    r = cliente.post(_url(activado.dispositivo, "suspender"), {"motivo": MOTIVO, "volver": volver})
    assert r["Location"] == LISTA


@pytest.mark.parametrize(
    "ruta",
    [
        "/panel/celulares/no-es-uuid/suspender/",
        "/panel/celulares/00000000-0000-0000-0000-000000000000/suspender/",
    ],
)
def test_celular_inexistente(cliente: Client, ruta: str) -> None:
    assert cliente.get(ruta).status_code == 404


def test_accion_desconocida(cliente: Client, activado: servicios.CelularActivado) -> None:
    assert cliente.post(_url(activado.dispositivo, "borrar"), {"motivo": MOTIVO}).status_code == 404


def test_revocado_ya_no_ofrece_acciones(
    cliente: Client, activado: servicios.CelularActivado, jefe: User
) -> None:
    d = activado.dispositivo
    r = cliente.post(_url(d, "revocar"), {"motivo": "Se lo robaron del puesto"})
    assert r.status_code == 302
    assert cliente.get(_url(d, "reactivar")).status_code == 302
    r = cliente.post(_url(d, "reactivar"), {"motivo": MOTIVO})
    assert r.status_code == 200 and "revocado" in r.content.decode()
    html = cliente.get(LISTA, {"estado": "revocados"}).content.decode()
    assert "Revocado" in html and "Reactivar" not in html


def test_ultima_checada_en_la_hora_del_puesto(
    cliente: Client, activado: servicios.CelularActivado, empleado: Any
) -> None:
    d = activado.dispositivo
    Checada.objects.create(
        empleado=empleado,
        dispositivo=d,
        puesto=d.puesto,
        fuera_de_puesto=False,
        zona_horaria=d.puesto.zona_horaria,
        tipo="ENTRADA",
        registrada_en=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
        fecha_local=date(2026, 12, 1),
        id_solicitud=uuid.uuid4(),
    )
    esperado = datetime(2026, 12, 1, 12, 0, tzinfo=UTC).astimezone(ZoneInfo(d.puesto.zona_horaria))
    assert f"{esperado:%d/%m/%Y %H:%M}" in cliente.get(LISTA).content.decode()
