from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from asistencia.seguridad import cuentas


class Command(BaseCommand):
    help = "Crea una cuenta de administrador y muestra su contraseña temporal una sola vez."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("usuario")

    def handle(self, *args: Any, **opciones: Any) -> None:
        try:
            nombre, clave = cuentas.crear_administrador(opciones["usuario"])
        except cuentas.CuentaInvalida as error:
            raise CommandError(str(error)) from None
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        self.stdout.write(cuentas.aviso(nombre, clave))
