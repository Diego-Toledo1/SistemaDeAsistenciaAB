"""Zona y ciudad sustituyen a Estado y a la empresa del servicio (D-075, D-078).

No hay forma de saber la ciudad de un servicio ya creado: si hubiera alguno, la
migración se detiene en vez de inventarla.
"""

import django.db.models.deletion
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps


def exigir_catalogos_vacios(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    for modelo in ("Estado", "Empresa", "Servicio", "Puesto"):
        if apps.get_model("catalogos", modelo).objects.exists():
            raise RuntimeError(f"Hay datos en {modelo}: decidir antes cómo tratarlos.")


def exigir_catalogos_vacios_al_revertir(
    apps: StateApps, schema_editor: BaseDatabaseSchemaEditor
) -> None:
    for modelo in ("Zona", "Ciudad", "Empresa", "Servicio", "Puesto"):
        if apps.get_model("catalogos", modelo).objects.exists():
            raise RuntimeError(f"Hay datos en {modelo}: revertir los perdería.")


class Migration(migrations.Migration):
    dependencies = [("catalogos", "0001_initial")]

    operations = [
        migrations.RunPython(exigir_catalogos_vacios, migrations.RunPython.noop),
        migrations.CreateModel(
            name="Zona",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("nombre", models.CharField(max_length=100, unique=True)),
                ("activa", models.BooleanField(default=True)),
            ],
            options={"ordering": ["nombre"]},
        ),
        migrations.CreateModel(
            name="Ciudad",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("nombre", models.CharField(max_length=100)),
                ("activa", models.BooleanField(default=True)),
                (
                    "zona",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="ciudades",
                        to="catalogos.zona",
                    ),
                ),
            ],
            options={"ordering": ["zona__nombre", "nombre"]},
        ),
        migrations.AddConstraint(
            model_name="ciudad",
            constraint=models.UniqueConstraint(
                fields=("zona", "nombre"), name="ciudad_unica_por_zona"
            ),
        ),
        migrations.RemoveConstraint(model_name="servicio", name="servicio_unico_por_empresa"),
        migrations.AlterModelOptions(
            name="servicio",
            options={"ordering": ["ciudad__zona__nombre", "ciudad__nombre", "nombre"]},
        ),
        migrations.RemoveField(model_name="servicio", name="empresa"),
        migrations.AddField(
            model_name="servicio",
            name="ciudad",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="servicios",
                to="catalogos.ciudad",
            ),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="servicio",
            constraint=models.UniqueConstraint(
                fields=("ciudad", "nombre"), name="servicio_unico_por_ciudad"
            ),
        ),
        migrations.RemoveField(model_name="puesto", name="estado"),
        migrations.DeleteModel(name="Estado"),
        migrations.RunPython(migrations.RunPython.noop, exigir_catalogos_vacios_al_revertir),
    ]
