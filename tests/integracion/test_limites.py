from __future__ import annotations

from datetime import datetime, timedelta
from ipaddress import ip_network
from unittest.mock import patch

import pytest
from django.test import RequestFactory, override_settings
from django.utils import timezone

from asistencia.comun.ip import ip_cliente
from asistencia.seguridad.limites import Intento, intentar, limpiar
from asistencia.seguridad.models import LimiteIntentos

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

T0 = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.get_fixed_timezone(0))
AMBITO = "admin_password"  # 5 intentos, ventana 15, bloqueo 15


def _en(minutos: float, clave: str = "a") -> Intento:
    momento = T0 + timedelta(minutes=minutos)
    with patch("asistencia.seguridad.limites.timezone.now", return_value=momento):
        return intentar(AMBITO, clave)


def test_bloquea_en_el_quinto_y_libera_a_los_15_minutos() -> None:
    assert [_en(i) for i in range(4)] == [Intento.PERMITIDO] * 4
    assert _en(4) is Intento.ULTIMO
    assert _en(5) is Intento.BLOQUEADO
    assert _en(18.99) is Intento.BLOQUEADO  # insistir no alarga el bloqueo
    assert _en(19) is Intento.PERMITIDO
    assert len(LimiteIntentos.objects.get().momentos) == 1


def test_la_ventana_es_deslizante() -> None:
    """Regresión: con ventana fija cabían casi el doble de intentos en el cambio."""
    assert _en(0) is Intento.PERMITIDO
    for _ in range(3):
        assert _en(14) is Intento.PERMITIDO
    assert _en(16) is Intento.PERMITIDO  # el del minuto 0 ya no cuenta
    assert _en(17) is Intento.ULTIMO  # tres del minuto 14, más 16 y 17
    assert _en(18) is Intento.BLOQUEADO


def test_la_ventana_vence() -> None:
    for i in range(4):
        _en(i)
    assert _en(15) is Intento.PERMITIDO


def test_claves_y_ambitos_separados() -> None:
    for _ in range(5):
        _en(0, "a")
    assert _en(0, "a") is Intento.BLOQUEADO
    assert _en(0, "b") is Intento.PERMITIDO
    assert intentar("admin_2fa", "a") is Intento.PERMITIDO


def test_limpiar_desbloquea_solo_esa_clave() -> None:
    for clave in "ab":
        for _ in range(5):
            _en(0, clave)
    limpiar(AMBITO, "a")
    assert _en(0, "a") is Intento.PERMITIDO
    assert _en(0, "b") is Intento.BLOQUEADO


def test_no_se_guarda_la_clave() -> None:
    intentar(AMBITO, "usuario-visible")
    assert "usuario-visible" not in str(LimiteIntentos.objects.values())


@override_settings(PROXIES_CONFIABLES=[ip_network("10.0.0.0/24")])
@pytest.mark.parametrize(
    ("remota", "cabecera", "esperada"),
    [
        ("203.0.113.9", "1.1.1.1", "203.0.113.9"),  # no viene del proxy: se ignora
        ("10.0.0.1", "198.51.100.7", "198.51.100.7"),
        ("10.0.0.1", "1.1.1.1, 198.51.100.7", "198.51.100.7"),  # el primero es inventado
        ("10.0.0.1", "198.51.100.7, 10.0.0.2", "198.51.100.7"),
        ("10.0.0.1", "basura", "10.0.0.1"),
        ("10.0.0.1", "fe80::1%x y", "10.0.0.1"),
        ("10.0.0.1", "", "10.0.0.1"),
        ("", "198.51.100.7", None),
    ],
)
def test_ip_cliente(remota: str, cabecera: str, esperada: str | None) -> None:
    peticion = RequestFactory().get("/", REMOTE_ADDR=remota, HTTP_X_FORWARDED_FOR=cabecera)
    assert ip_cliente(peticion) == esperada
