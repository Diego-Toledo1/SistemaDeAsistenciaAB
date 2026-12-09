"""Servicios de celulares: generar código, activar, revocar y reconocer el token."""

from __future__ import annotations

import hashlib
import sys
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.views.debug import ExceptionReporter

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.celular.acceso import poner_cookie
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import CodigoActivacion, Dispositivo

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


@pytest.fixture
def generado(puesto: Puesto, admin: User) -> servicios.CodigoGenerado:
    return servicios.generar_codigo(puesto, admin, "10.0.0.5")


def test_codigo_generado(generado: servicios.CodigoGenerado, puesto: Puesto, admin: User) -> None:
    assert len(generado.codigo) == 8
    assert len(servicios.ALFABETO_CODIGO) == 32
    assert not set(servicios.ALFABETO_CODIGO) & set("0O1I")
    assert set(generado.codigo) <= set(servicios.ALFABETO_CODIGO)
    registro = CodigoActivacion.objects.get(pk=generado.registro.pk)
    assert registro.codigo_hash != hashlib.sha256(generado.codigo.encode()).hexdigest()
    vida = registro.expira_en - registro.creado_en
    assert abs(vida - timedelta(minutes=15)) < timedelta(seconds=5)
    b = Bitacora.objects.get(accion="CODIGO_ACTIVACION_GENERADO")
    assert (b.actor, b.ip, b.objeto_id) == (admin, "10.0.0.5", str(registro.pk))
    assert b.detalle == {"puesto_id": puesto.pk}


@override_settings(CELULAR_CODIGO_MINUTOS=5)
def test_vida_del_codigo_configurable(puesto: Puesto, admin: User) -> None:
    registro = servicios.generar_codigo(puesto, admin).registro
    assert registro.expira_en - timezone.now() <= timedelta(minutes=5)


def test_puesto_inactivo_no_genera(puesto: Puesto, admin: User) -> None:
    Puesto.objects.update(activo=False)
    with pytest.raises(servicios.PuestoInactivo):
        servicios.generar_codigo(puesto, admin)
    assert not CodigoActivacion.objects.exists()


def test_activar(generado: servicios.CodigoGenerado, puesto: Puesto) -> None:
    activado = servicios.activar(generado.codigo, "10.0.0.9")
    d = Dispositivo.objects.get()
    assert (d.puesto, d.nombre, d.revocado) == (puesto, "Celular 1", False)
    assert len(activado.token) >= 43  # 32 bytes en base64url
    assert d.token_hash == hashlib.sha256(activado.token.encode()).hexdigest()
    registro = CodigoActivacion.objects.get()
    assert registro.usado_en is not None and registro.dispositivo == d
    b = Bitacora.objects.get(accion="CELULAR_ACTIVADO")
    assert (b.actor, b.ip, b.objeto_id) == (None, "10.0.0.9", str(d.pk))
    assert servicios.celular_de_token(activado.token) == d


def test_bitacora_y_repr_sin_secretos(generado: servicios.CodigoGenerado) -> None:
    activado = servicios.activar(generado.codigo)
    volcado = str(list(Bitacora.objects.values())) + repr(generado) + repr(activado)
    assert generado.codigo not in volcado
    assert activado.token not in volcado


def test_se_acepta_en_minusculas_con_espacios_y_guion(
    generado: servicios.CodigoGenerado,
) -> None:
    c = generado.codigo.lower()
    assert servicios.activar(f" {c[:4]}-{c[4:]} ").dispositivo


@pytest.mark.parametrize(
    "texto", ["", "ABC", "ABCDEFGHJ", "ABCD0EFG", "ABCD1EFG", "ÁBCDEFGH", "ßßßß", "\x00" * 8]
)
def test_codigo_con_formato_invalido(texto: str) -> None:
    assert servicios.normalizar_codigo(texto) is None
    with pytest.raises(servicios.CodigoInvalido):
        servicios.activar(texto)


def test_codigo_incorrecto(generado: servicios.CodigoGenerado) -> None:
    otro = "22222222" if generado.codigo != "22222222" else "33333333"
    with pytest.raises(servicios.CodigoInvalido):
        servicios.activar(otro)
    assert not Dispositivo.objects.exists()


def test_codigo_de_un_solo_uso(generado: servicios.CodigoGenerado) -> None:
    servicios.activar(generado.codigo)
    with pytest.raises(servicios.CodigoInvalido):
        servicios.activar(generado.codigo)
    assert Dispositivo.objects.count() == 1


@pytest.mark.parametrize(("delta", "sirve"), [(-1, True), (0, False), (1, False)])
def test_vencimiento_en_el_borde(
    generado: servicios.CodigoGenerado, delta: int, sirve: bool
) -> None:
    momento = generado.registro.expira_en + timedelta(microseconds=delta)
    with patch("asistencia.dispositivos.servicios.timezone.now", return_value=momento):
        if sirve:
            servicios.activar(generado.codigo)
        else:
            with pytest.raises(servicios.CodigoInvalido):
                servicios.activar(generado.codigo)
    assert Dispositivo.objects.exists() is sirve


def test_puesto_desactivado_antes_de_canjear(generado: servicios.CodigoGenerado) -> None:
    Puesto.objects.update(activo=False)
    with pytest.raises(servicios.CodigoInvalido):
        servicios.activar(generado.codigo)
    assert CodigoActivacion.objects.get().usado_en is None


def test_activar_y_revocar_bloquean_la_fila(
    generado: servicios.CodigoGenerado, admin: User
) -> None:
    with CaptureQueriesContext(connection) as consultas:
        d = servicios.activar(generado.codigo).dispositivo
        servicios.revocar(d.pk, "Celular perdido", admin)
    sql = [c["sql"] for c in consultas]
    for tabla, bloqueo in (
        ("dispositivos_codigoactivacion", "FOR UPDATE"),
        ("catalogos_puesto", "FOR NO KEY UPDATE"),
        ("dispositivos_dispositivo", "FOR UPDATE"),
    ):
        assert any(f'FROM "{tabla}"' in q and bloqueo in q for q in sql), tabla


def test_dos_celulares_en_el_mismo_puesto(puesto: Puesto, admin: User) -> None:
    nombres = [
        servicios.activar(servicios.generar_codigo(puesto, admin).codigo).dispositivo.nombre
        for _ in range(2)
    ]
    assert nombres == ["Celular 1", "Celular 2"]


def test_revocar(generado: servicios.CodigoGenerado, admin: User) -> None:
    activado = servicios.activar(generado.codigo)
    assert servicios.revocar(activado.dispositivo.pk, "Celular perdido", admin, "10.0.0.5") is True
    assert servicios.celular_de_token(activado.token) is None
    # La segunda vez no cambia nada ni se audita de nuevo.
    antes = Dispositivo.objects.get().revocado_en
    assert servicios.revocar(activado.dispositivo.pk, "Celular perdido", admin) is False
    assert Dispositivo.objects.get().revocado_en == antes
    b = Bitacora.objects.get(accion="CELULAR_REVOCADO")
    assert (b.actor, b.objeto_id) == (admin, str(activado.dispositivo.pk))


def test_revocar_uno_no_afecta_a_otro(puesto: Puesto, admin: User) -> None:
    a, b = (servicios.activar(servicios.generar_codigo(puesto, admin).codigo) for _ in range(2))
    servicios.revocar(a.dispositivo.pk, "Celular perdido", admin)
    assert servicios.celular_de_token(a.token) is None
    assert servicios.celular_de_token(b.token) == b.dispositivo


@pytest.mark.parametrize("token", ["", "x", "ñ" * 43])
def test_token_desconocido(dispositivo: Dispositivo, token: str) -> None:
    assert servicios.celular_de_token(token) is None


def test_el_hash_no_sirve_como_token(dispositivo: Dispositivo) -> None:
    assert servicios.celular_de_token(dispositivo.token_hash) is None


def test_el_hash_del_codigo_depende_de_la_llave(generado: servicios.CodigoGenerado) -> None:
    with (
        override_settings(SECRET_KEY="otra-llave-de-prueba"),  # noqa: S106
        pytest.raises(servicios.CodigoInvalido),
    ):
        servicios.activar(generado.codigo)


def test_token_demasiado_largo_ni_se_consulta(dispositivo: Dispositivo) -> None:
    with CaptureQueriesContext(connection) as consultas:
        assert servicios.celular_de_token("a" * 101) is None
    assert len(consultas) == 0


def test_reporte_de_error_sin_codigo_ni_token(generado: servicios.CodigoGenerado) -> None:
    peticion = RequestFactory().get("/celular/")
    peticion.COOKIES["asistencia_celular"] = "TOKEN-DE-PRUEBA"
    with patch.object(Dispositivo.objects, "create", side_effect=RuntimeError("fallo")):
        try:
            servicios.activar(generado.codigo)
        except RuntimeError:
            tipo, error, tb = sys.exc_info()
            assert tb is not None
            # Sin el marco de esta prueba, que sí tiene el código a la vista.
            reporte = ExceptionReporter(peticion, tipo, error, tb.tb_next).get_traceback_html()
    assert "RuntimeError" in reporte
    assert generado.codigo not in reporte
    assert "TOKEN-DE-PRUEBA" not in reporte


def test_poner_cookie_no_deja_el_token_en_el_reporte() -> None:
    respuesta = HttpResponse()
    token = "-".join(["TOKEN", "EN", "COOKIE"])
    with patch.object(HttpResponse, "set_cookie", side_effect=RuntimeError("fallo")):
        try:
            poner_cookie(respuesta, token)
        except RuntimeError:
            tipo, error, tb = sys.exc_info()
            assert tb is not None
            # El primer marco es esta prueba, que sí tiene el token a la vista.
            reporte = ExceptionReporter(None, tipo, error, tb.tb_next).get_traceback_html()
    assert token not in reporte


def test_puesto_inactivo_corta_el_acceso_y_reactivarlo_lo_devuelve(
    generado: servicios.CodigoGenerado,
) -> None:
    activado = servicios.activar(generado.codigo)
    Puesto.objects.update(activo=False)
    assert servicios.celular_de_token(activado.token) is None
    Puesto.objects.update(activo=True)
    assert servicios.celular_de_token(activado.token) == activado.dispositivo


def test_codigo_nuevo_no_anula_el_anterior(puesto: Puesto, admin: User) -> None:
    primero = servicios.generar_codigo(puesto, admin)
    servicios.generar_codigo(puesto, admin)
    assert servicios.activar(primero.codigo).dispositivo
