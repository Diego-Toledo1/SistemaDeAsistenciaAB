"""Bitácora de auditoría de las acciones de los administradores.

Solo inserción. ``detalle`` no debe llevar datos personales ni secretos
(contraseñas mensuales, tokens, ubicación).
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from asistencia.comun.inmutable import SoloInsercion


class Bitacora(SoloInsercion):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    creada_en = models.DateTimeField(default=timezone.now, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    accion = models.CharField(max_length=60)
    objeto_tipo = models.CharField(max_length=60, blank=True)
    objeto_id = models.CharField(max_length=64, blank=True)
    detalle = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [
            models.Index(fields=["accion", "creada_en"]),
            # Lista del panel: periodo y orden (D-132).
            models.Index(fields=["creada_en"], name="bitacora_creada_en"),
        ]

    def __str__(self) -> str:
        return f"{self.creada_en:%Y-%m-%d %H:%M} {self.accion}"
