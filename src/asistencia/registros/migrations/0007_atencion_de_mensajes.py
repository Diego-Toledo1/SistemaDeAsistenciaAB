"""Atención de mensajes de duda (parte 6c): tabla de solo inserción (trigger y permisos)."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("registros", "0006_mensajes_de_duda"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AtencionMensaje",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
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
                    "mensaje",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="atencion",
                        to="registros.mensajeduda",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("comentario__regex", "\\S{3,}")),
                        name="atencion_comentario_obligatorio",
                    )
                ],
            },
        ),
        *operaciones_inmutables("registros_atencionmensaje"),
    ]
