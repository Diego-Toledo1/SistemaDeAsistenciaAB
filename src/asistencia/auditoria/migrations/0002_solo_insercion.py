"""Bitácora: trigger anti UPDATE/DELETE/TRUNCATE y permisos."""

from django.db import migrations

from asistencia.comun.inmutable import operaciones_inmutables


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0001_initial")]

    operations = [*operaciones_inmutables("auditoria_bitacora")]
