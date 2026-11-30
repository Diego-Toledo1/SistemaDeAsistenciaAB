"""Guarda en la checada si fue fuera del puesto (D-028) y la zona horaria (D-046).

La tabla es evidencia de solo inserción: no se inventan valores para filas
previas. Si las hubiera, la migración se detiene.
"""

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


def exigir_tabla_vacia(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    if apps.get_model("registros", "Checada").objects.exists():
        raise RuntimeError("Hay checadas previas: decidir antes cómo tratarlas.")


class Migration(migrations.Migration):
    dependencies = [("registros", "0002_solo_insercion")]

    operations = [
        migrations.RunPython(exigir_tabla_vacia, migrations.RunPython.noop),
        migrations.AddField(
            model_name="checada",
            name="fuera_de_puesto",
            field=models.BooleanField(default=False),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="checada",
            name="zona_horaria",
            field=models.CharField(choices=ZONAS, default="America/Mexico_City", max_length=40),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="checada",
            constraint=models.CheckConstraint(
                condition=models.Q(("zona_horaria__in", [z for z, _ in ZONAS])),
                name="checada_zona_horaria_permitida",
            ),
        ),
    ]
