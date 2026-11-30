from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from asistencia.seguridad import cuentas


class Command(BaseCommand):
    help = "Da a un administrador una contraseña temporal nueva y cierra sus sesiones."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("usuario")

    def handle(self, *args: Any, **opciones: Any) -> None:
        try:
            nombre, clave = cuentas.restablecer(opciones["usuario"])
        except cuentas.CuentaInvalida as error:
            raise CommandError(str(error)) from None
        self.stdout.write(cuentas.aviso(nombre, clave))
