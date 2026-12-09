"""Horarios (D-124): horario activo o inactivo, historial de horario de solo
inserción (las asignaciones que ya existían se conservan) y "Cambio de horario"
en el historial de la persona.

No se revierte en producción: volver atrás recrea la restricción de una
asignación por fecha (falla si ya hay correcciones en la misma fecha) y borra
el autor y la hora de cada asignación (datos de auditoría)."""

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("personal", "0004_ajustes_de_falta"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="asignacionhorario",
            options={"ordering": ["empleado", "vigente_desde", "id"]},
        ),
        migrations.RemoveConstraint(
            model_name="asignacionhorario",
            name="asignacion_unica_por_fecha",
        ),
        migrations.RemoveConstraint(
            model_name="movimientoempleado",
            name="movimiento_tipo_valido",
        ),
        migrations.RemoveConstraint(
            model_name="movimientoempleado",
            name="movimiento_motivo_obligatorio",
        ),
        migrations.AddField(
            model_name="asignacionhorario",
            name="autor",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="asignacionhorario",
            name="creada_en",
            field=models.DateTimeField(default=django.utils.timezone.now, editable=False),
        ),
        migrations.AddField(
            model_name="horario",
            name="activo",
            field=models.BooleanField(default=True),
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
                    ("CAMBIO_HORARIO", "Cambio de horario"),
                    ("FALTA_MARCADA", "Falta marcada"),
                    ("FALTA_QUITADA", "Falta quitada"),
                    ("FALTA_DESHECHA", "Ajuste de falta deshecho"),
                ],
                max_length=20,
            ),
        ),
        migrations.AddIndex(
            model_name="asignacionhorario",
            index=models.Index(
                fields=["empleado", "vigente_desde"], name="asig_horario_empleado_dia"
            ),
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
                            "CAMBIO_HORARIO",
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
                                "CAMBIO_HORARIO",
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
        *operaciones_inmutables("personal_asignacionhorario"),
    ]
