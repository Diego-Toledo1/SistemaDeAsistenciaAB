"""Avisos de ``manage.py check --deploy`` para llaves que faltan."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def llaves(app_configs: Any = None, **kwargs: Any) -> list[Warning]:
    avisos = []
    if not settings.SEGUNDO_FACTOR_LLAVE:
        avisos.append(
            Warning(
                "Falta SEGUNDO_FACTOR_LLAVE: la clave de la app del segundo factor"
                " se guarda en claro en la base.",
                id="asistencia.W001",
            )
        )
    if not settings.REPORTES_LLAVE:
        avisos.append(
            Warning("Falta REPORTES_LLAVE: no se pueden exportar reportes.", id="asistencia.W002")
        )
    return avisos
