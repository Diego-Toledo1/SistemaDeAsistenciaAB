"""Mensajes de duda desde el celular (parte 6b): tabla de solo inserción (trigger y permisos)."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("catalogos", "0003_empresa_nombre_no_vacio"),
        ("dispositivos", "0001_initial"),
        ("personal", "0002_empresa_datos_y_vacaciones"),
        ("registros", "0005_revision_incidencia"),
    ]

    operations = [
        migrations.CreateModel(
            name="MensajeDuda",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "zona_horaria",
                    models.CharField(
                        choices=[
                            ("America/Mexico_City", "Centro (Ciudad de México)"),
                            ("America/Monterrey", "Centro (Monterrey)"),
                            ("America/Merida", "Centro (Mérida)"),
                            ("America/Bahia_Banderas", "Centro (Bahía de Banderas)"),
                            ("America/Chihuahua", "Centro (Chihuahua)"),
                            ("America/Matamoros", "Centro con horario de verano (Matamoros)"),
                            ("America/Cancun", "Sureste (Quintana Roo)"),
                            ("America/Mazatlan", "Pacífico (Sinaloa, Nayarit, BCS)"),
                            ("America/Hermosillo", "Pacífico sin horario de verano (Sonora)"),
                            (
                                "America/Ciudad_Juarez",
                                "Montaña con horario de verano (Ciudad Juárez)",
                            ),
                            ("America/Ojinaga", "Centro con horario de verano (Ojinaga)"),
                            ("America/Tijuana", "Noroeste con horario de verano (Baja California)"),
                        ],
                        max_length=40,
                    ),
                ),
                (
                    "enviado_en",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                ("fecha_local", models.DateField(editable=False)),
                ("texto", models.CharField(max_length=300)),
                ("id_solicitud", models.UUIDField(unique=True)),
                (
                    "dispositivo",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="dispositivos.dispositivo",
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
                (
                    "puesto",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="catalogos.puesto",
                    ),
                ),
            ],
            options={
                "ordering": ["-enviado_en"],
                "indexes": [
                    models.Index(fields=["empleado", "fecha_local"], name="duda_empleado_dia")
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("texto__regex", "\\S{3,}")),
                        name="duda_texto_obligatorio",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "zona_horaria__in",
                                [
                                    "America/Mexico_City",
                                    "America/Monterrey",
                                    "America/Merida",
                                    "America/Bahia_Banderas",
                                    "America/Chihuahua",
                                    "America/Matamoros",
                                    "America/Cancun",
                                    "America/Mazatlan",
                                    "America/Hermosillo",
                                    "America/Ciudad_Juarez",
                                    "America/Ojinaga",
                                    "America/Tijuana",
                                ],
                            )
                        ),
                        name="duda_zona_horaria_permitida",
                    ),
                ],
            },
        ),
        *operaciones_inmutables("registros_mensajeduda"),
    ]
