"""Administradores en el panel (D-107, D-132): historial de solo inserción de
desactivar y reactivar una cuenta, con motivo."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("seguridad", "0002_contrasena_temporal"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MovimientoAdministrador",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "tipo",
                    models.CharField(
                        choices=[("DESACTIVADO", "Desactivado"), ("REACTIVADO", "Reactivado")],
                        max_length=12,
                    ),
                ),
                ("motivo", models.CharField(max_length=200)),
                (
                    "creada_en",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                (
                    "autor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "usuario",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="movimientos_admin",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-creada_en"],
                "indexes": [
                    models.Index(fields=["usuario", "creada_en"], name="mov_admin_usuario")
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("tipo__in", ["DESACTIVADO", "REACTIVADO"])),
                        name="mov_admin_tipo_valido",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("motivo__regex", "\\S{3,}")),
                        name="mov_admin_con_motivo",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("autor", models.F("usuario")), _negated=True),
                        name="mov_admin_no_a_si_mismo",
                    ),
                ],
            },
        ),
        *operaciones_inmutables("seguridad_movimientoadministrador"),
    ]
