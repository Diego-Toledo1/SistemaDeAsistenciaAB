"""Las migraciones que cambian el catálogo no inventan datos (D-075, D-078)."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.operations.special import RunPython

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CATALOGOS = importlib.import_module("asistencia.catalogos.migrations.0002_zonas_y_ciudades")
PERSONAL = importlib.import_module("asistencia.personal.migrations.0002_empresa_datos_y_vacaciones")
MANUAL = importlib.import_module("asistencia.registros.migrations.0004_registro_manual")


def _estado(app: str, migracion: str) -> Any:
    return MigrationExecutor(connection).loader.project_state((app, migracion)).apps


class _Apps:
    """Registro de modelos falso: dice qué tablas tienen datos."""

    def __init__(self, con_datos: str = "") -> None:
        self.con_datos = con_datos

    def get_model(self, app: str, nombre: str) -> Any:
        hay = nombre == self.con_datos
        return SimpleNamespace(objects=SimpleNamespace(exists=lambda: hay))


@pytest.mark.parametrize("modelo", ["Estado", "Empresa", "Servicio", "Puesto"])
def test_catalogos_se_detiene_si_hay_datos(modelo: str) -> None:
    CATALOGOS.exigir_catalogos_vacios(_Apps(), None)
    with pytest.raises(RuntimeError, match=modelo):
        CATALOGOS.exigir_catalogos_vacios(_Apps(modelo), None)


@pytest.mark.parametrize("modelo", ["Zona", "Ciudad", "Empresa", "Servicio", "Puesto"])
def test_catalogos_no_revierte_con_datos(modelo: str) -> None:
    CATALOGOS.exigir_catalogos_vacios_al_revertir(_Apps(), None)
    with pytest.raises(RuntimeError, match=modelo):
        CATALOGOS.exigir_catalogos_vacios_al_revertir(_Apps(modelo), None)


def test_las_guardas_estan_en_la_migracion() -> None:
    funciones = [
        f
        for op in CATALOGOS.Migration.operations
        if isinstance(op, RunPython)
        for f in (op.code, op.reverse_code)
    ]
    assert CATALOGOS.exigir_catalogos_vacios in funciones
    assert CATALOGOS.exigir_catalogos_vacios_al_revertir in funciones
    primera = PERSONAL.Migration.operations[0]
    assert isinstance(primera, RunPython)
    assert primera.code is primera.reverse_code is PERSONAL.exigir_sin_empleados


def test_personal_se_detiene_si_hay_empleados(empleado: Any) -> None:
    with pytest.raises(RuntimeError, match="empresa"):
        PERSONAL.exigir_sin_empleados(_estado("personal", "0002_empresa_datos_y_vacaciones"), None)


def test_personal_sin_empleados_sigue() -> None:
    PERSONAL.exigir_sin_empleados(_estado("personal", "0002_empresa_datos_y_vacaciones"), None)


def test_registro_manual_tiene_guardas_de_ida_y_vuelta() -> None:
    primera, ultima = MANUAL.Migration.operations[0], MANUAL.Migration.operations[-1]
    assert isinstance(primera, RunPython) and isinstance(ultima, RunPython)
    # De ida, antes de cambiar nada; de vuelta, antes de borrar columnas.
    assert primera.code is MANUAL.exigir_sin_registros_manuales
    assert ultima.reverse_code is MANUAL.exigir_sin_registros_manuales


def test_registro_manual_se_detiene_si_hay_registros_manuales() -> None:
    class _Correcciones:
        def __init__(self, hay: bool) -> None:
            self.hay = hay

        def get_model(self, app: str, nombre: str) -> Any:
            hay = self.hay
            filtro = SimpleNamespace(exists=lambda: hay)
            return SimpleNamespace(objects=SimpleNamespace(filter=lambda **_: filtro))

    MANUAL.exigir_sin_registros_manuales(_Correcciones(False), None)
    with pytest.raises(RuntimeError, match="registros manuales"):
        MANUAL.exigir_sin_registros_manuales(_Correcciones(True), None)


def test_historial_de_puesto_empieza_con_el_puesto_actual(empleado: Any) -> None:
    from django.apps import apps

    from asistencia.personal.models import AsignacionPuesto

    historial = importlib.import_module(
        "asistencia.personal.migrations.0003_historial_y_movimientos"
    )
    assert not AsignacionPuesto.objects.exists()
    historial.puesto_inicial(apps, None)
    a = AsignacionPuesto.objects.get()
    assert (a.empleado_id, a.puesto_id, a.vigente_desde) == (
        empleado.pk,
        empleado.puesto_id,
        empleado.fecha_alta,
    )
    assert a.autor_id is None
