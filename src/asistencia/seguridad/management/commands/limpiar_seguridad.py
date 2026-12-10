from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from asistencia.seguridad import limpieza


class Command(BaseCommand):
    help = (
        "Borra límites de intentos vencidos, apps del segundo factor sin confirmar de más"
        " de un día y sesiones vencidas. Para correrlo una vez al día."
    )

    def handle(self, *args: Any, **opciones: Any) -> None:
        r = limpieza.limpiar(timezone.now())
        self.stdout.write(
            f"Límites vencidos: {r.limites}. Apps sin confirmar: {r.apps}."
            f" Sesiones vencidas: {r.sesiones}."
        )
