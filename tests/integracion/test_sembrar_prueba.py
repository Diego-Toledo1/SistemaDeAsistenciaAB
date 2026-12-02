from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Count

from asistencia.catalogos.models import Empresa, Puesto, Zona
from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.personal.models import AsignacionHorario, Empleado
from asistencia.personal.servicios import vigentes
from asistencia.registros.models import Checada

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


@pytest.fixture
def permitido(settings: Any) -> None:
    settings.DATOS_DE_PRUEBA = True
    settings.DEBUG = True


def _sembrar(**opciones: int) -> str:
    salida = StringIO()
    call_command("sembrar_prueba", stdout=salida, **opciones)
    return salida.getvalue()


def test_no_corre_si_no_esta_permitido(settings: Any) -> None:
    settings.DATOS_DE_PRUEBA = False
    with pytest.raises(CommandError, match="desarrollo"):
        _sembrar()
    assert not Empresa.objects.exists()


def test_sin_debug_no_corre(settings: Any) -> None:
    settings.DATOS_DE_PRUEBA = True
    settings.DEBUG = False
    with pytest.raises(CommandError, match="desarrollo"):
        _sembrar()


def test_manage_py_usa_la_configuracion_segura_por_omision() -> None:
    entorno = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    salida = subprocess.run(
        [
            sys.executable,
            "-c",
            "import manage, os, unittest.mock as m;"
            "m.patch('django.core.management.execute_from_command_line').start();"
            "manage.main(); print(os.environ['DJANGO_SETTINGS_MODULE'])",
        ],
        cwd=Path(__file__).resolve().parents[2],
        env=entorno,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert salida == "config.settings.base"


def test_la_configuracion_base_no_lo_permite(settings: Any) -> None:
    # Las pruebas heredan de base, como producción, y no lo activan.
    assert settings.DATOS_DE_PRUEBA is False


def test_no_toca_una_base_con_datos(permitido: None, empleado: Empleado) -> None:
    with pytest.raises(CommandError, match="ya tiene datos"):
        _sembrar()
    assert Empleado.objects.count() == 1
    assert not Checada.objects.exists()


@pytest.mark.parametrize("opciones", [{"empleados": 0}, {"empleados": 1001}, {"dias": 121}])
def test_opciones_fuera_de_rango(permitido: None, opciones: dict[str, int]) -> None:
    with pytest.raises(CommandError, match="Usa de"):
        _sembrar(**opciones)


def test_datos_coherentes(permitido: None) -> None:
    _sembrar(empleados=64, dias=10)
    assert set(Empresa.objects.values_list("nombre", flat=True)) == {"A&B", "Shalom", "Zabdi"}
    assert Zona.objects.count() == 3
    assert Puesto.objects.values("zona_horaria").distinct().count() == 2
    assert Empleado.objects.count() == AsignacionHorario.objects.count() == 64
    compartidos = Puesto.objects.annotate(n=Count("empleados__empresa", distinct=True))
    assert compartidos.filter(n=2).exists()
    for e in Empleado.objects.all():
        e.full_clean()
    for v in vigentes():
        assert not Checada.objects.filter(
            empleado_id=v.empleado_id, fecha_local__range=(v.primer_dia, v.ultimo_dia)
        ).exists()
    assert vigentes().exists()
    dias: dict[tuple[int, date], list[Checada]] = {}
    for c in Checada.objects.order_by("registrada_en"):
        assert c.fecha_local.weekday() != 6
        dias.setdefault((c.empleado_id, c.fecha_local), []).append(c)
    assert dias
    for checadas in dias.values():
        tipos = [TipoChecada(c.tipo) for c in checadas]
        assert tipos == list(SECUENCIA[: len(tipos)])


def test_no_se_siembra_dos_veces(permitido: None) -> None:
    _sembrar(empleados=3, dias=1)
    with pytest.raises(CommandError, match="ya tiene datos"):
        _sembrar(empleados=3, dias=1)
