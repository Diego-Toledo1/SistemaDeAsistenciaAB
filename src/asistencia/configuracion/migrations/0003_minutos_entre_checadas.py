"""Tiempo mínimo entre checadas (D-044): 5 minutos también en las versiones previas."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("configuracion", "0002_solo_insercion_y_valores_iniciales")]

    operations = [
        migrations.AddField(
            model_name="configuracionreglas",
            name="minutos_entre_checadas",
            field=models.PositiveSmallIntegerField(default=5),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="configuracionreglas",
            constraint=models.CheckConstraint(
                condition=models.Q(("minutos_entre_checadas__lte", 60)),
                name="config_entre_checadas_rango",
            ),
        ),
    ]
