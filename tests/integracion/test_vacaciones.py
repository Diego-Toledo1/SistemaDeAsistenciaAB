"""Vacaciones: registrar, cancelar, límites y auditoría (D-072, D-081)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.personal.models import CancelacionVacaciones, Empleado, Vacaciones
from asistencia.personal.servicios import (
    VacacionesInvalidas,
    VacacionesYaCanceladas,
    cancelar_vacaciones,
    registrar_vacaciones,
    vigentes,
)
from asistencia.registros.models import Checada

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

A, B = date(2026, 12, 7), date(2026, 12, 12)
UN_DIA = timedelta(days=1)


def _rechaza(empleado: Empleado, primero: date, ultimo: date, admin: User, texto: str) -> None:
    antes = (Vacaciones.objects.count(), Bitacora.objects.count())
    with pytest.raises(VacacionesInvalidas, match=texto):
        registrar_vacaciones(empleado.pk, primero, ultimo, admin)
    assert (Vacaciones.objects.count(), Bitacora.objects.count()) == antes


def test_registrar_queda_en_la_bitacora(empleado: Empleado, admin: User) -> None:
    v = registrar_vacaciones(empleado.pk, A, B, admin, ip="10.8.0.2")
    assert list(vigentes()) == [v]
    b = Bitacora.objects.get()
    assert (b.accion, b.actor, b.objeto_id, b.ip) == (
        "VACACIONES_REGISTRADAS",
        admin,
        str(v.pk),
        "10.8.0.2",
    )
    assert b.detalle == {
        "empleado": empleado.pk,
        "primer_dia": "2026-12-07",
        "ultimo_dia": "2026-12-12",
    }
    assert empleado.nombre_completo not in str(b.detalle)


def test_un_solo_dia(empleado: Empleado, admin: User) -> None:
    assert registrar_vacaciones(empleado.pk, A, A, admin)


def test_fechas_invertidas(empleado: Empleado, admin: User) -> None:
    _rechaza(empleado, B, A, admin, "igual o posterior")
    with pytest.raises(IntegrityError), transaction.atomic():
        Vacaciones.objects.create(empleado=empleado, primer_dia=B, ultimo_dia=A, autor=admin)


@pytest.mark.parametrize(
    ("primero", "ultimo"),
    [(A, B), (A - UN_DIA, A), (B, B + UN_DIA), (A + UN_DIA, B - UN_DIA), (A - UN_DIA, B + UN_DIA)],
)
def test_no_se_cruzan(empleado: Empleado, admin: User, primero: date, ultimo: date) -> None:
    registrar_vacaciones(empleado.pk, A, B, admin)
    _rechaza(empleado, primero, ultimo, admin, "cruzan")


def test_contiguas_y_de_otra_persona_se_permiten(
    empleado: Empleado, empresa: Empresa, admin: User
) -> None:
    registrar_vacaciones(empleado.pk, A, B, admin)
    registrar_vacaciones(empleado.pk, B + UN_DIA, B + UN_DIA, admin)
    registrar_vacaciones(empleado.pk, A - UN_DIA, A - UN_DIA, admin)
    otro = Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=empleado.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    assert registrar_vacaciones(otro.pk, A, B, admin)


def test_fuera_del_tiempo_del_empleado(empleado: Empleado, admin: User) -> None:
    _rechaza(empleado, date(2025, 12, 31), date(2026, 1, 2), admin, "ingreso")
    empleado.fecha_baja = B
    empleado.save()
    _rechaza(empleado, A, B + UN_DIA, admin, "baja")
    assert registrar_vacaciones(empleado.pk, A, B, admin)


def test_con_checadas_en_esos_dias_se_permite(
    empleado: Empleado, checada: Checada, admin: User
) -> None:
    # D-081: checar en vacaciones es incidencia, no impide corregir el periodo.
    dia = checada.fecha_local
    v = registrar_vacaciones(empleado.pk, dia - UN_DIA, dia, admin)
    cancelar_vacaciones(v.pk, admin)
    assert registrar_vacaciones(empleado.pk, dia - UN_DIA, dia + UN_DIA, admin)


@pytest.mark.parametrize(
    ("campo", "valor", "valido"),
    [
        ("fecha_baja", B, True),
        ("fecha_baja", B - UN_DIA, False),
        ("fecha_alta", A, True),
        ("fecha_alta", A + UN_DIA, False),
    ],
)
def test_mover_alta_o_baja_respeta_las_vacaciones(
    empleado: Empleado, admin: User, campo: str, valor: date, valido: bool
) -> None:
    v = registrar_vacaciones(empleado.pk, A, B, admin)
    setattr(empleado, campo, valor)
    if valido:
        empleado.full_clean()
    else:
        with pytest.raises(ValidationError, match="cancélalas"):
            empleado.full_clean()
        cancelar_vacaciones(v.pk, admin)
        empleado.full_clean()


def test_cancelar(empleado: Empleado, admin: User) -> None:
    v = registrar_vacaciones(empleado.pk, A, B, admin)
    cancelar_vacaciones(v.pk, admin, ip="10.8.0.2")
    assert not vigentes().exists()
    b = Bitacora.objects.get(accion="VACACIONES_CANCELADAS")
    assert (b.actor, b.objeto_id, b.ip) == (admin, str(v.pk), "10.8.0.2")
    with pytest.raises(VacacionesYaCanceladas):
        cancelar_vacaciones(v.pk, admin)
    assert Bitacora.objects.filter(accion="VACACIONES_CANCELADAS").count() == 1
    assert registrar_vacaciones(empleado.pk, A, B, admin)  # las canceladas no estorban


def test_no_se_modifican_ni_se_borran(empleado: Empleado, admin: User) -> None:
    v = registrar_vacaciones(empleado.pk, A, B, admin)
    c = cancelar_vacaciones(v.pk, admin)
    for obj in (v, c):
        with pytest.raises(RegistroInmutable):
            obj.save()
        with pytest.raises(RegistroInmutable):
            obj.delete()
    for sql in (
        "UPDATE personal_vacaciones SET ultimo_dia = ultimo_dia + 1",
        "DELETE FROM personal_cancelacionvacaciones",
    ):
        with (
            pytest.raises(DatabaseError, match="solo inserción"),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(sql)
    assert CancelacionVacaciones.objects.count() == 1
