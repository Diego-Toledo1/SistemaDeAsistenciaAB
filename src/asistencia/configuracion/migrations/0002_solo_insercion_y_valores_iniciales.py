"""Configuración: solo inserción y primera versión de las reglas (espec. v0.3)."""

from datetime import date

from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

from asistencia.comun.inmutable import operaciones_inmutables
from asistencia.dominio.reglas import VALORES_INICIALES


def sembrar(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    ConfiguracionReglas = apps.get_model("configuracion", "ConfiguracionReglas")
    ConfiguracionReglas.objects.create(
        vigente_desde=date(2026, 1, 1),
        motivo="Valores iniciales de la especificación v0.3 (D-012, D-020 a D-022). "
        "Pendiente de aprobación del jefe.",
        **VALORES_INICIALES,
    )


class Migration(migrations.Migration):
    dependencies = [("configuracion", "0001_initial")]

    operations = [
        migrations.RunPython(sembrar, migrations.RunPython.noop),
        *operaciones_inmutables("configuracion_configuracionreglas"),
    ]
