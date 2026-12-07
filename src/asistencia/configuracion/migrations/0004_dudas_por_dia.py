"""Dudas por persona al día desde el celular (D-101): 3, también en las versiones previas."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("configuracion", "0003_minutos_entre_checadas")]

    operations = [
        migrations.AddField(
            model_name="configuracionreglas",
            name="dudas_por_dia",
            field=models.PositiveSmallIntegerField(default=3),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="configuracionreglas",
            constraint=models.CheckConstraint(
                condition=models.Q(("dudas_por_dia__lte", 20)),
                name="config_dudas_por_dia_rango",
            ),
        ),
    ]
