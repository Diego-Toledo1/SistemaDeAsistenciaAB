from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from asistencia.auditoria.models import Bitacora
from asistencia.seguridad import claves_app
from asistencia.seguridad.models import AppCodigos


class Command(BaseCommand):
    help = (
        "Cifra en la base las claves de las apps del segundo factor que siguen en claro."
        " Necesita SEGUNDO_FACTOR_LLAVE. No muestra ninguna clave."
    )

    def handle(self, *args: Any, **opciones: Any) -> None:
        if not claves_app.hay_llave():
            raise CommandError("Falta SEGUNDO_FACTOR_LLAVE en el entorno.")
        cifradas = 0
        for app in AppCodigos.objects.exclude(key__startswith=claves_app.PREFIJO):
            app.save(update_fields=["key"])
            cifradas += 1
        if cifradas:
            Bitacora.objects.create(accion="SEGUNDO_FACTOR_CIFRADO", detalle={"apps": cifradas})
        self.stdout.write(f"Apps cifradas: {cifradas}.")
