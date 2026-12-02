"""Empresa y datos del empleado (D-066, D-071, D-078) y vacaciones (D-072).

La empresa de una persona no se puede inventar: si ya hay empleados, la
migración se detiene.
"""

import uuid

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

from asistencia.comun.inmutable import operaciones_inmutables


def exigir_sin_empleados(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    if apps.get_model("personal", "Empleado").objects.exists():
        raise RuntimeError("Hay empleados: decidir antes a qué empresa pertenece cada uno.")


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("catalogos", "0002_zonas_y_ciudades"),
        ("personal", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(exigir_sin_empleados, exigir_sin_empleados),
        migrations.AddField(
            model_name="empleado",
            name="empresa",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="empleados",
                to="catalogos.empresa",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="empleado",
            name="telefono",
            field=models.CharField(
                blank=True,
                default="",
                max_length=10,
                validators=[
                    django.core.validators.RegexValidator(
                        r"^[0-9]{10}\Z", "Escribe los 10 dígitos, sin espacios."
                    )
                ],
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="empleado",
            name="fecha_nacimiento",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="empleado",
            name="genero",
            field=models.CharField(
                choices=[
                    ("MUJER", "Mujer"),
                    ("HOMBRE", "Hombre"),
                    ("SIN_ESPECIFICAR", "Sin especificar"),
                ],
                default="SIN_ESPECIFICAR",
                max_length=20,
            ),
        ),
        migrations.AddConstraint(
            model_name="empleado",
            constraint=models.CheckConstraint(
                condition=models.Q(("genero__in", ["MUJER", "HOMBRE", "SIN_ESPECIFICAR"])),
                name="empleado_genero_valido",
            ),
        ),
        migrations.AddConstraint(
            model_name="empleado",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("telefono", ""), ("telefono__regex", "^[0-9]{10}$"), _connector="OR"
                ),
                name="empleado_telefono_valido",
            ),
        ),
        migrations.AddConstraint(
            model_name="empleado",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("fecha_nacimiento__isnull", True),
                    ("fecha_nacimiento__lt", models.F("fecha_alta")),
                    _connector="OR",
                ),
                name="empleado_nace_antes_de_alta",
            ),
        ),
        migrations.CreateModel(
            name="Vacaciones",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("primer_dia", models.DateField()),
                ("ultimo_dia", models.DateField()),
                (
                    "creada_en",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                (
                    "autor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "empleado",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="vacaciones",
                        to="personal.empleado",
                    ),
                ),
            ],
            options={"ordering": ["-primer_dia"]},
        ),
        migrations.AddIndex(
            model_name="vacaciones",
            index=models.Index(fields=["empleado", "primer_dia"], name="vacaciones_empleado_dia"),
        ),
        migrations.AddConstraint(
            model_name="vacaciones",
            constraint=models.CheckConstraint(
                condition=models.Q(("ultimo_dia__gte", models.F("primer_dia"))),
                name="vacaciones_fechas_en_orden",
            ),
        ),
        migrations.CreateModel(
            name="CancelacionVacaciones",
            fields=[
                (
                    "vacaciones",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        primary_key=True,
                        related_name="cancelacion",
                        serialize=False,
                        to="personal.vacaciones",
                    ),
                ),
                (
                    "creada_en",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                (
                    "autor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        *operaciones_inmutables("personal_vacaciones"),
        *operaciones_inmutables("personal_cancelacionvacaciones"),
    ]
