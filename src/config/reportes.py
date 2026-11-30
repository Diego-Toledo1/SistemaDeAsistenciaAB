"""Qué se oculta en los reportes de error de Django."""

from __future__ import annotations

import re

from django.views.debug import SafeExceptionReporterFilter


class FiltroReportes(SafeExceptionReporterFilter):
    # La cookie del celular es su credencial y el filtro de Django no la conoce.
    hidden_settings = re.compile(
        SafeExceptionReporterFilter.hidden_settings.pattern + "|ASISTENCIA_CELULAR",
        flags=re.IGNORECASE,
    )
