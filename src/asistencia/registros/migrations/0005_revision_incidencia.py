"""Revisión de incidencias (parte 5c): tabla de solo inserción (trigger y permisos)."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("personal", "0002_empresa_datos_y_vacaciones"),
        ("registros", "0004_registro_manual"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="RevisionIncidencia",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("fecha", models.DateField()),
                ("incidencia", models.CharField(max_length=30)),
                ("comentario", models.CharField(max_length=200)),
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
                        related_name="+",
                        to="personal.empleado",
                    ),
                ),
            ],
            options={
                "ordering": ["-fecha"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("empleado", "fecha", "incidencia"),
                        name="revision_una_por_incidencia",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "incidencia__in",
                                [
                                    "FALTA",
                                    "RETARDO",
                                    "SALIDA_FALTANTE",
                                    "COMIDA_SIN_MARCAR",
                                    "COMIDA_SIN_REGRESO",
                                    "COMIDA_CORTA",
                                    "COMIDA_LARGA",
                                    "FUERA_DE_PUESTO",
                                    "CHECO_EN_VACACIONES",
                                    "SECUENCIA_INCOMPLETA",
                                    "HORAS_DESORDENADAS",
                                    "FUERA_DEL_PERIODO",
                                    "CHECADA_SUSTITUIDA",
                                ],
                            )
                        ),
                        name="revision_incidencia_conocida",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("comentario__regex", "\\S{3,}")),
                        name="revision_comentario_obligatorio",
                    ),
                ],
            },
        ),
        *operaciones_inmutables("registros_revisionincidencia"),
    ]
