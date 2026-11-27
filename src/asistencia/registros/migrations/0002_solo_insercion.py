"""Checadas y correcciones: trigger anti UPDATE/DELETE/TRUNCATE y permisos."""

from django.db import migrations

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [("registros", "0001_initial")]

    operations = [
        *operaciones_inmutables("registros_checada"),
        *operaciones_inmutables("registros_correccion"),
    ]
