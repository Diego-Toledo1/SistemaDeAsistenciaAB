"""Tablas de solo inserción (checadas, correcciones, configuración, bitácora).

Tres capas, por si una falla:
1. Django: ``save()`` sobre un registro existente, ``delete()`` y
   ``QuerySet.update()/delete()`` lanzan ``RegistroInmutable``.
2. PostgreSQL: un trigger rechaza UPDATE, DELETE y TRUNCATE con cualquier
   cuenta (``operaciones_inmutables``).
3. Permisos: el rol de la aplicación (``DB_ROL_APP``) solo tiene SELECT e
   INSERT sobre estas tablas (``operaciones_inmutables``).
"""

from __future__ import annotations

import re
from typing import Any, NoReturn

from django.conf import settings
from django.db import models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.operations.base import Operation
from django.db.migrations.operations.special import RunPython, RunSQL
from django.db.migrations.state import StateApps


class RegistroInmutable(Exception):
    """Se intentó modificar o borrar un registro de solo inserción."""


class _QuerySetInmutable(models.QuerySet[Any]):
    def update(self, **kwargs: Any) -> NoReturn:
        raise RegistroInmutable("Los registros de esta tabla no se modifican.")

    def delete(self) -> NoReturn:
        raise RegistroInmutable("Los registros de esta tabla no se borran.")


class SoloInsercion(models.Model):
    objects = _QuerySetInmutable.as_manager()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise RegistroInmutable("Los registros de esta tabla no se modifican.")
        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        raise RegistroInmutable("Los registros de esta tabla no se borran.")


_FUNCION_SQL = """
CREATE OR REPLACE FUNCTION asistencia_rechazar_modificacion() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'La tabla % es de solo inserción (%)', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$;
"""

_IDENTIFICADOR = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def _validar_identificador(nombre: str) -> str:
    if not _IDENTIFICADOR.fullmatch(nombre):
        raise ValueError(f"Identificador SQL no válido: {nombre!r}")
    return nombre


def _permisos_rol_app(tabla: str) -> RunPython:
    def aplicar(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
        rol = getattr(settings, "DB_ROL_APP", "")
        if not rol:
            return
        rol = _validar_identificador(rol)
        with schema_editor.connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [rol])
            if cursor.fetchone() is None:
                return
            cursor.execute(f'REVOKE ALL ON TABLE "{tabla}" FROM "{rol}"')
            cursor.execute(f'GRANT SELECT, INSERT ON TABLE "{tabla}" TO "{rol}"')

    return RunPython(aplicar, RunPython.noop)


def operaciones_inmutables(tabla: str) -> list[Operation]:
    """Operaciones de migración que vuelven ``tabla`` de solo inserción."""
    tabla = _validar_identificador(tabla)
    return [
        RunSQL(_FUNCION_SQL, RunSQL.noop),
        RunSQL(
            f"""
            CREATE TRIGGER {tabla}_sin_update_delete
                BEFORE UPDATE OR DELETE ON "{tabla}"
                FOR EACH ROW EXECUTE FUNCTION asistencia_rechazar_modificacion();
            CREATE TRIGGER {tabla}_sin_truncate
                BEFORE TRUNCATE ON "{tabla}"
                FOR EACH STATEMENT EXECUTE FUNCTION asistencia_rechazar_modificacion();
            """,
            f"""
            DROP TRIGGER IF EXISTS {tabla}_sin_update_delete ON "{tabla}";
            DROP TRIGGER IF EXISTS {tabla}_sin_truncate ON "{tabla}";
            """,
        ),
        _permisos_rol_app(tabla),
    ]
