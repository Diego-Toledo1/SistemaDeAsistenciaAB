"""Panel, Administradores (D-107, D-132): ver y desactivar con el código de la app;
reactivar por comando con una contraseña temporal nueva."""

from __future__ import annotations

from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import Client
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.auditoria.models import Bitacora
from asistencia.personal.empleados import DatosInvalidos
from asistencia.seguridad import administradores as servicio
from asistencia.seguridad import segundo_factor
from asistencia.seguridad.models import (
    LimiteIntentos,
    MovimientoAdministrador,
    TipoMovimientoAdministrador,
)
from tests.integracion.utiles import cliente_verificado, codigo_app, codigo_malo

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/administradores/"
MOTIVO = "Ya no trabaja en la empresa"


def _url(u: User) -> str:
    return f"/panel/administradores/{u.pk}/desactivar/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_jefe", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def app(jefe: User, cliente: Client) -> TOTPDevice:
    return TOTPDevice.objects.get(user=jefe)


@pytest.fixture
def otro(db: None) -> User:
    u = User.objects.create_user(username="admin_otro", is_staff=True)
    TOTPDevice.objects.create(user=u, name="app", confirmed=True)
    return u


def test_exige_administrador(otro: User) -> None:
    anonimo = Client()
    assert anonimo.get(LISTA).status_code == 404
    assert anonimo.post(_url(otro), {"motivo": MOTIVO, "codigo": "123456"}).status_code == 404
    assert User.objects.get(pk=otro.pk).is_active


def test_lista(cliente: Client, jefe: User, otro: User) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/administradores/"' in html
    assert "admin_jefe" in html and "(tú)" in html and "admin_otro" in html
    assert "App de códigos configurada" in html and "Nunca" in html
    assert f'href="{_url(otro)}"' in html
    assert f'href="{_url(jefe)}"' not in html  # no a uno mismo
    assert f"/panel/bitacora/?admin={otro.pk}" in html


def test_desactivar(cliente: Client, app: TOTPDevice, jefe: User, otro: User) -> None:
    sesion_del_otro = cliente_verificado(otro)
    assert sesion_del_otro.get("/panel/").status_code == 200
    assert "¿Desactivar la cuenta admin_otro?" in cliente.get(_url(otro)).content.decode()
    r = cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo_app(app)})
    assert (r.status_code, r["Location"]) == (302, LISTA)
    assert not User.objects.get(pk=otro.pk).is_active
    m = MovimientoAdministrador.objects.get()
    assert (m.usuario, m.tipo, m.motivo, m.autor) == (
        otro,
        TipoMovimientoAdministrador.DESACTIVADO,
        MOTIVO,
        jefe,
    )
    b = Bitacora.objects.get(accion="ADMINISTRADOR_DESACTIVADO")
    assert (b.actor, b.objeto_id) == (jefe, str(otro.pk)) and MOTIVO not in str(b.detalle)
    # Su sesión abierta ya no sirve.
    assert sesion_del_otro.get("/panel/").status_code in (302, 404)
    assert sesion_del_otro.get(LISTA).status_code in (302, 404)
    # Doble envío.
    r = cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo_app(app)})
    assert r.status_code == 302 and MovimientoAdministrador.objects.count() == 1
    html = cliente.get(LISTA).content.decode()
    assert "Se desactivó la cuenta admin_otro" in html and "ya estaba desactivada" in html
    assert "Desactivada" in html and MOTIVO in html


def test_codigo_incorrecto_o_vacio(cliente: Client, app: TOTPDevice, otro: User) -> None:
    for codigo in ("", codigo_malo(app), "abcdef", "\uff11\uff12\uff13\uff14\uff15\uff16"):
        r = cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo})
        html = r.content.decode()
        assert r.status_code == 200 and 'id="id_codigo-e"' in html
        assert f'value="{codigo}"' not in html or codigo == ""
    assert User.objects.get(pk=otro.pk).is_active


def test_motivo_invalido_no_gasta_el_codigo(cliente: Client, app: TOTPDevice, otro: User) -> None:
    codigo = codigo_app(app)
    r = cliente.post(_url(otro), {"motivo": "123", "codigo": codigo})
    assert r.status_code == 200 and 'id="id_motivo-e"' in r.content.decode()
    r = cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo})
    assert r.status_code == 302 and not User.objects.get(pk=otro.pk).is_active


def test_no_a_si_mismo(cliente: Client, app: TOTPDevice, jefe: User) -> None:
    r = cliente.post(_url(jefe), {"motivo": MOTIVO, "codigo": codigo_app(app)})
    assert r.status_code == 302
    assert User.objects.get(pk=jefe.pk).is_active
    assert "propia cuenta" in cliente.get(LISTA).content.decode()
    with pytest.raises(IntegrityError), transaction.atomic():
        MovimientoAdministrador.objects.create(
            usuario=jefe, tipo="DESACTIVADO", motivo=MOTIVO, autor=jefe
        )


def test_actor_desactivado_en_medio(jefe: User, otro: User) -> None:
    # Carrera: otro administrador desactivó al actor mientras llenaba el formulario.
    User.objects.filter(pk=jefe.pk).update(is_active=False)
    app = TOTPDevice.objects.create(user=jefe, name="app", confirmed=True)
    with pytest.raises(DatosInvalidos, match="ya no está activa"):
        servicio.desactivar(otro.pk, MOTIVO, codigo_app(app), jefe)
    assert User.objects.get(pk=otro.pk).is_active


def test_cuenta_que_no_es_de_administrador(cliente: Client) -> None:
    normal = User.objects.create_user(username="no_admin")
    r = cliente.get(_url(normal))
    assert r.status_code == 302 and normal.is_active
    assert cliente.get("/panel/administradores/999999/desactivar/").status_code == 302


def test_reactivar_por_comando(jefe: User, otro: User) -> None:
    app = TOTPDevice.objects.create(user=jefe, name="app2", confirmed=True)
    otro.set_password("vieja-clave-123")
    otro.save()
    servicio.desactivar(otro.pk, MOTIVO, codigo_app(app), jefe)
    salida = StringIO()
    call_command(
        "reactivar_administrador", "ADMIN_OTRO", motivo="Regresó a la empresa", stdout=salida
    )
    otro.refresh_from_db()
    assert otro.is_active and not otro.check_password("vieja-clave-123")
    assert "Contraseña temporal" in salida.getvalue()
    m = MovimientoAdministrador.objects.order_by("-creada_en").first()
    assert m is not None and (m.tipo, m.autor) == (TipoMovimientoAdministrador.REACTIVADO, None)
    assert Bitacora.objects.filter(accion="ADMINISTRADOR_REACTIVADO", actor=None).exists()
    with pytest.raises(CommandError, match="ya está activa"):
        call_command("reactivar_administrador", "admin_otro", motivo="Otra vez")
    with pytest.raises(CommandError):
        call_command("reactivar_administrador", "nadie", motivo="Regresó a la empresa")


def test_reactivar_exige_motivo(jefe: User, otro: User) -> None:
    User.objects.filter(pk=otro.pk).update(is_active=False)
    with pytest.raises(CommandError):
        call_command("reactivar_administrador", "admin_otro", motivo="12")
    assert not User.objects.get(pk=otro.pk).is_active


def test_desactivar_exige_csrf(jefe: User, otro: User) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert c.post(_url(otro), {"motivo": MOTIVO, "codigo": "123456"}).status_code == 403


def test_codigos_incorrectos_cuentan_para_el_limite(
    cliente: Client, app: TOTPDevice, jefe: User, otro: User
) -> None:
    """Regresión: el error revertía el intento y se podían probar códigos sin límite."""
    for _ in range(25):
        cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo_malo(app)})
    assert LimiteIntentos.objects.filter(ambito__startswith="admin_2fa").exists()
    r = cliente.post(_url(otro), {"motivo": MOTIVO, "codigo": codigo_app(app)})
    assert r.status_code == 200 and 'id="id_codigo-e"' in r.content.decode()
    assert User.objects.get(pk=otro.pk).is_active
    assert Bitacora.objects.filter(accion="ACCESO_BLOQUEADO", objeto_id=str(jefe.pk)).exists()


def test_no_gasta_respaldo_si_ya_estaba_desactivada(jefe: User, otro: User) -> None:
    app = TOTPDevice.objects.create(user=jefe, name="app", confirmed=True)
    codigos = segundo_factor.generar_respaldos(jefe, None)
    User.objects.filter(pk=otro.pk).update(is_active=False)  # otro administrador ganó
    assert servicio.desactivar(otro.pk, MOTIVO, codigos[0], jefe) is False
    assert segundo_factor.respaldos_restantes(jefe) == len(codigos)
    assert app.pk


def test_reactivar_no_adivina_entre_mayusculas(jefe: User) -> None:
    for nombre in ("Ana_admin", "ana_admin"):
        User.objects.create_user(username=nombre, is_staff=True, is_active=False)
    with pytest.raises(CommandError, match="única"):
        call_command("reactivar_administrador", "ANA_ADMIN", motivo="Regresó a la empresa")
    call_command(
        "reactivar_administrador", "ana_admin", motivo="Regresó a la empresa", stdout=StringIO()
    )
    assert User.objects.get(username="ana_admin").is_active
    assert not User.objects.get(username="Ana_admin").is_active
