"""Celulares en el panel (D-127): celular suspendido e historial de solo
inserción de suspender, reactivar y revocar, con motivo."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [
        ("catalogos", "0003_empresa_nombre_no_vacio"),
        ("dispositivos", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MovimientoCelular",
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
                        choices=[
                            ("SUSPENDIDO", "Suspendido"),
                            ("REACTIVADO", "Reactivado"),
                            ("REVOCADO", "Revocado"),
                        ],
                        max_length=12,
                    ),
                ),
                ("motivo", models.CharField(max_length=200)),
                (
                    "creada_en",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
            ],
            options={
                "ordering": ["-creada_en"],
            },
        ),
        migrations.AddField(
            model_name="dispositivo",
            name="suspendido_en",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddConstraint(
            model_name="dispositivo",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("suspendido_en__isnull", True),
                    ("suspendido_en__gte", models.F("activado_en")),
                    _connector="OR",
                ),
                name="dispositivo_suspendido_despues_de_activado",
            ),
        ),
        migrations.AddField(
            model_name="movimientocelular",
            name="autor",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="movimientocelular",
            name="dispositivo",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="movimientos",
                to="dispositivos.dispositivo",
            ),
        ),
        migrations.AddIndex(
            model_name="movimientocelular",
            index=models.Index(fields=["dispositivo", "creada_en"], name="mov_celular_disp"),
        ),
        migrations.AddConstraint(
            model_name="movimientocelular",
            constraint=models.CheckConstraint(
                condition=models.Q(("tipo__in", ["SUSPENDIDO", "REACTIVADO", "REVOCADO"])),
                name="mov_celular_tipo_valido",
            ),
        ),
        migrations.AddConstraint(
            model_name="movimientocelular",
            constraint=models.CheckConstraint(
                condition=models.Q(("motivo__regex", "\\S{3,}")), name="mov_celular_con_motivo"
            ),
        ),
        *operaciones_inmutables("dispositivos_movimientocelular"),
    ]
