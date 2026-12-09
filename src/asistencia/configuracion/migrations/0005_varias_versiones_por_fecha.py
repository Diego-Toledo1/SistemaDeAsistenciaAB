"""Reglas desde el panel (D-130): varias versiones en la misma fecha (vale la
creada al último), para corregir una versión sin borrarla."""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("configuracion", "0004_dudas_por_dia"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="configuracionreglas",
            options={
                "get_latest_by": ["vigente_desde", "creada_en"],
                "ordering": ["-vigente_desde", "-creada_en"],
            },
        ),
        migrations.AlterField(
            model_name="configuracionreglas",
            name="vigente_desde",
            field=models.DateField(),
        ),
        migrations.AddIndex(
            model_name="configuracionreglas",
            index=models.Index(fields=["vigente_desde", "creada_en"], name="config_vigente_orden"),
        ),
    ]
