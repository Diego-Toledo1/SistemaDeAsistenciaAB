"""Selector de empresa de la barra de arriba (P-025, D-161).

Guía: ``docs/Guia del sistema.md``, sección 1.1.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.panel.empresa import CLAVE_SESION
from asistencia.personal.models import Empleado
from asistencia.registros.models import MensajeDuda
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

ELEGIR = "/panel/empresa/"
EMPLEADOS = "/panel/empleados/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_empresa", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def otra(db: None) -> Empresa:
    return Empresa.objects.create(nombre="Shalom ficticia")


@pytest.fixture
def personas(puesto: Puesto, empresa: Empresa, otra: Empresa) -> dict[str, Empleado]:
    def alta(nombre: str, de: Empresa) -> Empleado:
        return Empleado.objects.create(
            nombre_completo=nombre,
            tipo="GUARDIA",
            empresa=de,
            puesto=puesto,
            fecha_alta=date(2026, 1, 1),
        )

    return {
        "ana": alta("Ana Primera Ficticia", empresa),
        "beto": alta("Beto Segundo Ficticio", otra),
    }


def _elegida(cliente: Client) -> object:
    return cliente.session.get(CLAVE_SESION)


def _lateral(html: str) -> str:
    return re.search(r'<div class="marca">.*?<small>(.*?)</small>', html, re.S).group(1)  # type: ignore[union-attr]


def test_sin_elegir_son_todas_y_solo_se_ofrecen_las_activas(
    cliente: Client, personas: dict[str, Empleado], otra: Empresa
) -> None:
    Empresa.objects.create(nombre="Zabdi inactiva", activa=False)
    html = cliente.get(EMPLEADOS).content.decode()
    assert _lateral(html) == "Todas las empresas"
    assert "Ana Primera" in html and "Beto Segundo" in html
    selector = html.split('id="empresa-panel"')[1].split("</select>")[0]
    assert "Shalom ficticia" in selector and "Empresa ficticia" in selector
    assert "Zabdi inactiva" not in selector
    # El filtro "Empresa" de cada página desaparece: lo sustituye el de arriba.
    assert 'id="f-empresa"' not in html


def test_elegir_filtra_y_vuelve_a_la_misma_pantalla(
    cliente: Client, personas: dict[str, Empleado], otra: Empresa
) -> None:
    r = cliente.post(ELEGIR, {"empresa": otra.pk, "siguiente": "/panel/empleados/?tipo=GUARDIA"})
    assert r.status_code == 302 and r["Location"] == "/panel/empleados/?tipo=GUARDIA"
    assert _elegida(cliente) == otra.pk
    html = cliente.get(EMPLEADOS).content.decode()
    assert _lateral(html) == "Shalom ficticia"
    assert "Beto Segundo" in html and "Ana Primera" not in html
    assert f'<option value="{otra.pk}" selected>' in html
    # Se conserva en otras secciones y la dirección no la cambia.
    html = cliente.get(EMPLEADOS, {"empresa": personas["ana"].empresa_id}).content.decode()
    assert "Beto Segundo" in html and "Ana Primera" not in html
    # "Todas" la quita.
    cliente.post(ELEGIR, {"empresa": "todas"})
    assert _elegida(cliente) is None
    html = cliente.get(EMPLEADOS).content.decode()
    assert "Ana Primera" in html and "Beto Segundo" in html


def test_doble_envio_deja_lo_mismo(cliente: Client, otra: Empresa) -> None:
    for _ in range(3):
        r = cliente.post(ELEGIR, {"empresa": otra.pk})
        assert r.status_code == 302
    assert _elegida(cliente) == otra.pk
    assert "no se puede elegir" not in cliente.get(EMPLEADOS).content.decode()


@pytest.mark.parametrize(
    "valor",
    ["", "abc", "-1", "0", "01", "99999", " 1", "1 ", "1.0", "\u0661", "1e3", "x" * 5000, "todas "],
)
def test_valores_raros_no_cambian_la_eleccion(cliente: Client, otra: Empresa, valor: str) -> None:
    cliente.post(ELEGIR, {"empresa": otra.pk})
    r = cliente.post(ELEGIR, {"empresa": valor}, follow=True)
    assert r.status_code == 200
    assert "Esa empresa no se puede elegir" in r.content.decode()
    assert _elegida(cliente) == otra.pk


def test_empresa_inactiva_no_se_elige_y_si_se_desactiva_vuelven_todas(
    cliente: Client, personas: dict[str, Empleado], otra: Empresa
) -> None:
    inactiva = Empresa.objects.create(nombre="Inactiva ficticia", activa=False)
    cliente.post(ELEGIR, {"empresa": inactiva.pk})
    assert _elegida(cliente) is None
    cliente.post(ELEGIR, {"empresa": otra.pk})
    Empresa.objects.filter(pk=otra.pk).update(activa=False)
    html = cliente.get(EMPLEADOS).content.decode()
    assert _lateral(html) == "Todas las empresas" and "Ana Primera" in html
    assert _elegida(cliente) is None


@pytest.mark.parametrize(
    "siguiente",
    [
        "https://otro.example/panel/",
        "//otro.example/panel/",
        "/\\otro.example/panel/",
        "javascript:alert(1)",
        "/administracion/",
        "panel/",
        "",
        "/panel/" + "x" * 3000,
    ],
)
def test_nunca_regresa_fuera_del_panel(cliente: Client, otra: Empresa, siguiente: str) -> None:
    r = cliente.post(ELEGIR, {"empresa": otra.pk, "siguiente": siguiente})
    assert r.status_code == 302 and r["Location"] == "/panel/"


def test_solo_con_post_csrf_y_administrador(jefe: User, otra: Empresa) -> None:
    cliente = cliente_verificado(jefe)
    assert cliente.get(ELEGIR, {"empresa": otra.pk}).status_code == 405
    assert _elegida(cliente) is None
    con_csrf = Client(enforce_csrf_checks=True)
    con_csrf.cookies = cliente.cookies
    assert con_csrf.post(ELEGIR, {"empresa": otra.pk}).status_code == 403
    assert _elegida(cliente) is None
    anonimo = Client()
    assert anonimo.post(ELEGIR, {"empresa": otra.pk}).status_code in (302, 404)
    assert CLAVE_SESION not in anonimo.session
    sin_factor = Client()
    sin_factor.force_login(User.objects.create_user(username="sin_factor", is_staff=True))
    assert sin_factor.post(ELEGIR, {"empresa": otra.pk}).status_code in (302, 404)
    assert CLAVE_SESION not in sin_factor.session


def test_no_va_a_la_bitacora_y_cada_administrador_tiene_la_suya(
    cliente: Client, otra: Empresa
) -> None:
    antes = Bitacora.objects.count()
    cliente.post(ELEGIR, {"empresa": otra.pk})
    assert Bitacora.objects.count() == antes
    segundo = cliente_verificado(User.objects.create_user(username="otro_admin", is_staff=True))
    assert _lateral(segundo.get(EMPLEADOS).content.decode()) == "Todas las empresas"


def test_inicio_y_mensajes_cuentan_solo_la_empresa_elegida(
    cliente: Client,
    personas: dict[str, Empleado],
    otra: Empresa,
    dispositivo: Dispositivo,
) -> None:
    for e in (personas["ana"], personas["beto"], personas["beto"]):
        cuando = datetime(2026, 11, 25, 15, 30, tzinfo=UTC)
        MensajeDuda.objects.create(
            empleado=e,
            dispositivo=dispositivo,
            puesto=e.puesto,
            zona_horaria="America/Cancun",
            enviado_en=cuando,
            fecha_local=cuando.date(),
            texto="No llegó mi relevo",
            id_solicitud=uuid.uuid4(),
        )

    def cuenta_menu(html: str) -> str:
        return re.search(r'class="cuenta">(\d+)', html).group(1)  # type: ignore[union-attr]

    assert cuenta_menu(cliente.get("/panel/").content.decode()) == "3"
    cliente.post(ELEGIR, {"empresa": otra.pk})
    inicio = cliente.get("/panel/").content.decode()
    assert cuenta_menu(inicio) == "2"
    assert cuenta_menu(cliente.get("/panel/catalogos/").content.decode()) == "2"
    mensajes = cliente.get("/panel/mensajes/").content.decode()
    assert "Beto Segundo" in mensajes and "Ana Primera" not in mensajes
    cliente.post(ELEGIR, {"empresa": personas["ana"].empresa_id})
    assert cuenta_menu(cliente.get("/panel/").content.decode()) == "1"


def test_reportes_trae_la_empresa_elegida_y_se_puede_cambiar(
    cliente: Client, empresa: Empresa, otra: Empresa
) -> None:
    def select_reporte(**pedido: int) -> str:
        html = cliente.get("/panel/reportes/", pedido).content.decode()
        return html.split('id="r-empresa"')[1].split("</select>")[0]

    assert "selected" not in select_reporte()
    cliente.post(ELEGIR, {"empresa": otra.pk})
    assert f'<option value="{otra.pk}" selected>' in select_reporte()
    # Lo que se pidió en Reportes manda sobre el selector.
    reporte = select_reporte(empresa=empresa.pk)
    assert f'<option value="{empresa.pk}" selected>' in reporte
    assert f'<option value="{otra.pk}" selected>' not in reporte
