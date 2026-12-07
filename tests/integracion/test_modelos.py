from __future__ import annotations

from datetime import date, time
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.db import DataError, IntegrityError, transaction

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.configuracion.models import ConfiguracionReglas, SinConfiguracion, reglas_vigentes
from asistencia.personal.models import Empleado, Horario

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


def test_reglas_iniciales_sembradas() -> None:
    r = reglas_vigentes(date(2026, 11, 27))
    assert r.tolerancia_entrada_min == 15
    assert r.dias_laborales == frozenset(range(6))
    assert (r.duracion_comida_min, r.tolerancia_comida_min) == (60, 0)


def test_nueva_version_no_cambia_dias_anteriores() -> None:
    ConfiguracionReglas.objects.create(
        vigente_desde=date(2027, 1, 1),
        tolerancia_entrada_min=10,
        dias_laborales=[0, 1, 2, 3, 4],
        regla_comida="B",
        duracion_comida_min=60,
        tolerancia_comida_min=0,
        minutos_entre_checadas=5,
        dudas_por_dia=3,
        motivo="Prueba de versión nueva",
    )
    assert reglas_vigentes(date(2026, 12, 31)).tolerancia_entrada_min == 15
    assert reglas_vigentes(date(2027, 1, 1)).tolerancia_entrada_min == 10


def test_sin_configuracion_antes_de_la_primera_version() -> None:
    with pytest.raises(SinConfiguracion):
        reglas_vigentes(date(2025, 12, 31))


def test_nombre_normalizado_se_calcula_al_guardar(empleado: Empleado) -> None:
    assert empleado.nombre_normalizado == "ficticia persona uno"
    empleado.nombre_completo = "Persona Ficticia Dos"
    empleado.save()
    empleado.refresh_from_db()
    assert empleado.nombre_normalizado == "dos ficticia persona"


def test_baja_antes_de_alta_se_rechaza(empleado: Empleado) -> None:
    empleado.fecha_baja = date(2025, 12, 31)
    with pytest.raises(IntegrityError), transaction.atomic():
        empleado.save()


def test_activo_en(empleado: Empleado) -> None:
    empleado.fecha_baja = date(2026, 6, 30)
    assert empleado.activo_en(date(2026, 6, 30))
    assert not empleado.activo_en(date(2026, 7, 1))
    assert not empleado.activo_en(date(2025, 12, 31))


def test_horario_que_cruza_medianoche_no_es_valido() -> None:
    h = Horario(nombre="Nocturno", hora_entrada=time(22, 0), duracion_min=480)
    with pytest.raises(ValidationError):
        h.full_clean()


def test_zona_horaria_fuera_de_la_lista_se_rechaza(puesto: Puesto) -> None:
    puesto.zona_horaria = "Europe/Madrid"
    with pytest.raises(ValidationError):
        puesto.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        puesto.save()


@pytest.mark.parametrize("nombre", ["", " ", "\t \n"])
def test_empresa_sin_nombre_se_rechaza(nombre: str) -> None:
    # Su nombre va en el título del celular (D-080).
    with pytest.raises(IntegrityError), transaction.atomic():
        Empresa.objects.create(nombre=nombre)


def test_dos_empresas_en_el_mismo_puesto(empleado: Empleado) -> None:
    otra = Empresa.objects.create(nombre="Otra empresa ficticia")
    companero = Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=otra,
        puesto=empleado.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    assert companero.puesto == empleado.puesto
    assert companero.empresa != empleado.empresa


def test_empleado_sin_empresa_se_rechaza(puesto: Puesto) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Empleado.objects.create(
            nombre_completo="Persona Ficticia",
            tipo="GUARDIA",
            puesto=puesto,
            fecha_alta=date(2026, 1, 1),
        )


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("telefono", "55 1234 567"),
        ("telefono", "555123456"),
        ("telefono", "55512345678"),
        ("telefono", "555123456\n"),
        ("telefono", "٥٥٥١٢٣٤٥٦٧"),
        ("genero", "OTRO"),
        ("fecha_nacimiento", date(2026, 1, 1)),
    ],
)
def test_datos_del_empleado_invalidos(empleado: Empleado, campo: str, valor: Any) -> None:
    setattr(empleado, campo, valor)
    with pytest.raises(ValidationError):
        empleado.full_clean()
    with pytest.raises((IntegrityError, DataError)), transaction.atomic():
        empleado.save()


def test_datos_del_empleado_validos(empleado: Empleado) -> None:
    assert empleado.edad_en(date(2026, 12, 1)) is None
    empleado.telefono = "0001234567"
    empleado.genero = "MUJER"
    empleado.fecha_nacimiento = date(1970, 12, 2)
    empleado.full_clean()
    empleado.save()
    assert empleado.edad_en(date(2026, 12, 1)) == 55


def test_nombres_repetidos_en_catalogos(puesto: Puesto) -> None:
    ciudad = puesto.servicio.ciudad
    otra_zona = Zona.objects.create(nombre="Otra zona ficticia")
    otra = Ciudad.objects.create(zona=otra_zona, nombre=ciudad.nombre)
    Servicio.objects.create(ciudad=otra, nombre=puesto.servicio.nombre)
    assert str(otra) != str(ciudad)
    for crear in (
        lambda: Zona.objects.create(nombre=otra_zona.nombre),
        lambda: Ciudad.objects.create(zona=otra_zona, nombre=ciudad.nombre),
        lambda: Servicio.objects.create(ciudad=otra, nombre=puesto.servicio.nombre),
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            crear()
