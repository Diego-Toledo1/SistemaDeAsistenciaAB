"""Bitácora en el panel (D-132): índice por fecha para el periodo y el orden."""

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("auditoria", "0002_solo_insercion"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddIndex(
            model_name="bitacora",
            index=models.Index(fields=["creada_en"], name="bitacora_creada_en"),
        ),
    ]
