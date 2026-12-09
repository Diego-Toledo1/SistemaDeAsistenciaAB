from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from asistencia.personal.empleados import DatosInvalidos
from asistencia.seguridad import administradores, cuentas


class Command(BaseCommand):
    help = (
        "Reactiva un administrador desactivado desde el panel, con una contraseña temporal"
        " nueva (la anterior ya no sirve)."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("usuario")
        parser.add_argument("--motivo", required=True, help="Por qué se reactiva.")

    def handle(self, *args: Any, **opciones: Any) -> None:
        try:
            nombre, clave = administradores.reactivar(opciones["usuario"], opciones["motivo"])
        except (cuentas.CuentaInvalida, DatosInvalidos) as error:
            raise CommandError(str(error)) from None
        self.stdout.write(cuentas.aviso(nombre, clave))
