"""Limpieza periódica de seguridad: borra solo lo que ya no cuenta."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.utils import timezone

from asistencia.seguridad import limites, limpieza
from asistencia.seguridad.limites import Intento
from asistencia.seguridad.models import AppCodigos, LimiteIntentos

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


def _fila(ambito: str, *, hace_min: list[int], bloqueo_en_min: int | None = None) -> LimiteIntentos:
    ahora = timezone.now()
    return LimiteIntentos.objects.create(
        ambito=ambito,
        clave_hash=uuid.uuid4().hex,
        momentos=[ahora - timedelta(minutes=m) for m in hace_min],
        bloqueado_hasta=ahora + timedelta(minutes=bloqueo_en_min)
        if bloqueo_en_min is not None
        else None,
    )


def test_no_perdona_bloqueos_ni_intentos_vigentes(db: None) -> None:
    ventana = 15  # admin_password: 5 intentos en 15 minutos
    vigente = _fila("admin_password", hace_min=[1, 2])
    bloqueado = _fila("admin_password", hace_min=[60, 61], bloqueo_en_min=5)
    vencido = _fila("admin_password", hace_min=[ventana + 1, 40])
    bloqueo_cumplido = _fila("admin_password", hace_min=[90], bloqueo_en_min=-1)
    vacio = _fila("admin_2fa", hace_min=[])
    viejo_ambito = _fila("ya_no_existe", hace_min=[1])
    r = limpieza.limpiar(timezone.now())
    quedan = set(LimiteIntentos.objects.values_list("pk", flat=True))
    assert quedan == {vigente.pk, bloqueado.pk}
    assert r.limites == 4
    assert {vencido.pk, bloqueo_cumplido.pk, vacio.pk, viejo_ambito.pk}.isdisjoint(quedan)


def test_bloqueo_real_sobrevive_a_la_limpieza(db: None) -> None:
    for _ in range(5):
        ultimo = limites.intentar("admin_password", "cuenta-ficticia")
    assert ultimo is Intento.ULTIMO
    limpieza.limpiar(timezone.now())
    assert limites.intentar("admin_password", "cuenta-ficticia") is Intento.BLOQUEADO


def test_apps_sin_confirmar_de_mas_de_un_dia(db: None) -> None:
    u = User.objects.create_user(username="admin_limpieza", is_staff=True)
    vieja = AppCodigos.objects.create(user=u, name="app", confirmed=False)
    reciente = AppCodigos.objects.create(user=u, name="app", confirmed=False)
    confirmada = AppCodigos.objects.create(user=u, name="app", confirmed=True)
    hace_dos_dias = timezone.now() - timedelta(days=2)
    AppCodigos.objects.filter(pk__in=[vieja.pk, confirmada.pk]).update(created_at=hace_dos_dias)
    limpieza.limpiar(timezone.now())
    quedan = set(AppCodigos.objects.values_list("pk", flat=True))
    assert quedan == {reciente.pk, confirmada.pk}  # la confirmada nunca se borra


def test_sesiones_vencidas_y_comando(db: None) -> None:
    viva, vencida = SessionStore(), SessionStore()
    viva.create()
    vencida.create()
    Session.objects.filter(session_key=vencida.session_key).update(
        expire_date=timezone.now() - timedelta(minutes=1)
    )
    call_command("limpiar_seguridad")
    assert list(Session.objects.values_list("session_key", flat=True)) == [viva.session_key]


def test_apps_pendientes_sin_fecha_tambien(db: None) -> None:
    u = User.objects.create_user(username="admin_sin_fecha", is_staff=True)
    vieja = AppCodigos.objects.create(user=u, name="app", confirmed=False)
    confirmada = AppCodigos.objects.create(user=u, name="app", confirmed=True)
    AppCodigos.objects.filter(pk__in=[vieja.pk, confirmada.pk]).update(created_at=None)
    limpieza.limpiar(timezone.now())
    assert list(AppCodigos.objects.values_list("pk", flat=True)) == [confirmada.pk]
