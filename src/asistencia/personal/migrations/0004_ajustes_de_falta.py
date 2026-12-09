"""Ajustes de falta (parte 7c, P-019): falta marcada, quitada y deshecha en el historial."""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("personal", "0003_historial_y_movimientos"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="movimientoempleado",
            name="movimiento_tipo_valido",
        ),
        migrations.RemoveConstraint(
            model_name="movimientoempleado",
            name="movimiento_motivo_obligatorio",
        ),
        migrations.AlterField(
            model_name="movimientoempleado",
            name="tipo",
            field=models.CharField(
                choices=[
                    ("ALTA", "Alta"),
                    ("DATOS", "Cambio de datos"),
                    ("BAJA", "Baja"),
                    ("BAJA_DESHECHA", "Baja deshecha"),
                    ("CAMBIO_PUESTO", "Cambio de puesto"),
                    ("FALTA_MARCADA", "Falta marcada"),
                    ("FALTA_QUITADA", "Falta quitada"),
                    ("FALTA_DESHECHA", "Ajuste de falta deshecho"),
                ],
                max_length=20,
            ),
        ),
        migrations.AddIndex(
            model_name="movimientoempleado",
            index=models.Index(fields=["empleado", "fecha"], name="movimiento_empleado_fecha"),
        ),
        migrations.AddConstraint(
            model_name="movimientoempleado",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "tipo__in",
                        [
                            "ALTA",
                            "DATOS",
                            "BAJA",
                            "BAJA_DESHECHA",
                            "CAMBIO_PUESTO",
                            "FALTA_MARCADA",
                            "FALTA_QUITADA",
                            "FALTA_DESHECHA",
                        ],
                    )
                ),
                name="movimiento_tipo_valido",
            ),
        ),
        migrations.AddConstraint(
            model_name="movimientoempleado",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        (
                            "tipo__in",
                            [
                                "BAJA",
                                "BAJA_DESHECHA",
                                "CAMBIO_PUESTO",
                                "FALTA_MARCADA",
                                "FALTA_QUITADA",
                                "FALTA_DESHECHA",
                            ],
                        ),
                        _negated=True,
                    ),
                    ("motivo__regex", "\\S{3,}"),
                    _connector="OR",
                ),
                name="movimiento_motivo_obligatorio",
            ),
        ),
        migrations.AddConstraint(
            model_name="movimientoempleado",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("tipo__in", ["FALTA_MARCADA", "FALTA_QUITADA", "FALTA_DESHECHA"]),
                        _negated=True,
                    ),
                    ("fecha__isnull", False),
                    _connector="OR",
                ),
                name="movimiento_ajuste_falta_con_fecha",
            ),
        ),
    ]
