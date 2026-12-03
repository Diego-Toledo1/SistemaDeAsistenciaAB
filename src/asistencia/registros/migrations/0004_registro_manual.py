"""Registro manual completo (D-051, D-067) y corrección de registros manuales (D-088).

La corrección AGREGAR guarda puesto, zona horaria, si fue fuera de su puesto y
la ubicación en texto, para el cálculo y los reportes. Ajustar o anular pueden
apuntar a un registro manual (``correccion_corregida``).

La tabla es evidencia de solo inserción: no se inventan valores para registros
manuales previos. Si los hubiera, la migración se detiene.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

# Copia fija: una migración no debe cambiar si cambia el catálogo.
ZONAS = [
    ("America/Mexico_City", "Centro (Ciudad de México)"),
    ("America/Monterrey", "Centro (Monterrey)"),
    ("America/Merida", "Centro (Mérida)"),
    ("America/Bahia_Banderas", "Centro (Bahía de Banderas)"),
    ("America/Chihuahua", "Centro (Chihuahua)"),
    ("America/Matamoros", "Centro con horario de verano (Matamoros)"),
    ("America/Cancun", "Sureste (Quintana Roo)"),
    ("America/Mazatlan", "Pacífico (Sinaloa, Nayarit, BCS)"),
    ("America/Hermosillo", "Pacífico sin horario de verano (Sonora)"),
    ("America/Ciudad_Juarez", "Montaña con horario de verano (Ciudad Juárez)"),
    ("America/Ojinaga", "Centro con horario de verano (Ojinaga)"),
    ("America/Tijuana", "Noroeste con horario de verano (Baja California)"),
]


def exigir_sin_registros_manuales(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    if apps.get_model("registros", "Correccion").objects.filter(accion="AGREGAR").exists():
        raise RuntimeError(
            "Hay registros manuales: decidir antes cómo tratarlos (no se inventan ni se pierden datos)."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("catalogos", "0002_zonas_y_ciudades"),
        ("registros", "0003_checada_fuera_de_puesto_y_zona"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(exigir_sin_registros_manuales, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="correccion",
            name="correccion_campos_segun_accion",
        ),
        migrations.AddField(
            model_name="correccion",
            name="correccion_corregida",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="correcciones",
                to="registros.correccion",
            ),
        ),
        migrations.AddField(
            model_name="correccion",
            name="fuera_de_puesto",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="correccion",
            name="puesto",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="catalogos.puesto",
            ),
        ),
        migrations.AddField(
            model_name="correccion",
            name="ubicacion_texto",
            field=models.CharField(blank=True, default="", max_length=300),
        ),
        migrations.AddField(
            model_name="correccion",
            name="zona_horaria",
            field=models.CharField(blank=True, choices=ZONAS, max_length=40, null=True),
        ),
        migrations.AddConstraint(
            model_name="correccion",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("accion", "AJUSTAR_HORA"),
                        ("instante_corregido__isnull", False),
                        models.Q(
                            models.Q(
                                ("checada__isnull", False), ("correccion_corregida__isnull", True)
                            ),
                            models.Q(
                                ("checada__isnull", True), ("correccion_corregida__isnull", False)
                            ),
                            _connector="OR",
                        ),
                        ("fuera_de_puesto__isnull", True),
                        ("puesto__isnull", True),
                        ("tipo__isnull", True),
                        ("ubicacion_texto", ""),
                        ("zona_horaria__isnull", True),
                    ),
                    models.Q(
                        ("accion", "AGREGAR"),
                        ("checada__isnull", True),
                        ("correccion_corregida__isnull", True),
                        ("fuera_de_puesto__isnull", False),
                        ("instante_corregido__isnull", False),
                        ("puesto__isnull", False),
                        ("tipo__in", ["ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"]),
                        ("tipo__isnull", False),
                        ("ubicacion_texto__regex", "\\S{3,}"),
                        ("zona_horaria__in", [z for z, _ in ZONAS]),
                        ("zona_horaria__isnull", False),
                    ),
                    models.Q(
                        ("accion", "ANULAR"),
                        ("instante_corregido__isnull", True),
                        models.Q(
                            models.Q(
                                ("checada__isnull", False), ("correccion_corregida__isnull", True)
                            ),
                            models.Q(
                                ("checada__isnull", True), ("correccion_corregida__isnull", False)
                            ),
                            _connector="OR",
                        ),
                        ("fuera_de_puesto__isnull", True),
                        ("puesto__isnull", True),
                        ("tipo__isnull", True),
                        ("ubicacion_texto", ""),
                        ("zona_horaria__isnull", True),
                    ),
                    _connector="OR",
                ),
                name="correccion_campos_segun_accion",
            ),
        ),
        # Al revertir corre primero: se detiene antes de borrar columnas con evidencia.
        migrations.RunPython(migrations.RunPython.noop, exigir_sin_registros_manuales),
    ]
