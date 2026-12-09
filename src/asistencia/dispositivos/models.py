"""Celulares del puesto. El celular activado es la credencial del empleado.

Solo se guarda el hash del token (SHA-256) y del código de activación
(HMAC-SHA-256), nunca el valor. El flujo está en ``servicios.py``.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from asistencia.catalogos.models import Puesto
from asistencia.comun.inmutable import SoloInsercion


class Dispositivo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="dispositivos")
    nombre = models.CharField(max_length=100)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    activado_en = models.DateTimeField()
    revocado_en = models.DateTimeField(null=True, blank=True)
    # Suspendido (D-076, D-127): no checa hasta que se reactive, sin código nuevo.
    suspendido_en = models.DateTimeField(null=True, blank=True)
    ultima_actividad = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(token_hash__regex=r"^[0-9a-f]{64}$"),  # noqa: S106 (es un hash, no un secreto)
                name="dispositivo_token_hash_sha256",
            ),
            models.CheckConstraint(
                condition=models.Q(revocado_en__isnull=True)
                | models.Q(revocado_en__gte=models.F("activado_en")),
                name="dispositivo_revocado_despues_de_activado",
            ),
            models.CheckConstraint(
                condition=models.Q(suspendido_en__isnull=True)
                | models.Q(suspendido_en__gte=models.F("activado_en")),
                name="dispositivo_suspendido_despues_de_activado",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.puesto})"

    @property
    def revocado(self) -> bool:
        return self.revocado_en is not None

    @property
    def suspendido(self) -> bool:
        return self.suspendido_en is not None


class CodigoActivacion(models.Model):
    """Código de un solo uso y vida corta que genera un administrador."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="codigos")
    codigo_hash = models.CharField(max_length=64, unique=True, editable=False)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    expira_en = models.DateTimeField()
    usado_en = models.DateTimeField(null=True, blank=True)
    dispositivo = models.OneToOneField(
        Dispositivo, on_delete=models.PROTECT, null=True, blank=True, related_name="codigo"
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(codigo_hash__regex=r"^[0-9a-f]{64}$"),
                name="codigo_hash_sha256",
            ),
            models.CheckConstraint(
                condition=models.Q(expira_en__gt=models.F("creado_en")),
                name="codigo_expira_despues_de_creado",
            ),
            models.CheckConstraint(
                condition=models.Q(usado_en__isnull=True, dispositivo__isnull=True)
                | models.Q(usado_en__isnull=False, dispositivo__isnull=False),
                name="codigo_usado_con_dispositivo",
            ),
        ]

    def __str__(self) -> str:
        return f"Código para {self.puesto} (expira {self.expira_en:%Y-%m-%d %H:%M})"


MOTIVO_MAXIMO = 200


class TipoMovimientoCelular(models.TextChoices):
    SUSPENDIDO = "SUSPENDIDO", "Suspendido"
    REACTIVADO = "REACTIVADO", "Reactivado"
    REVOCADO = "REVOCADO", "Revocado"


class MovimientoCelular(SoloInsercion):
    """Historial del celular: suspender, reactivar y revocar, con motivo (D-127).

    El motivo no va a la bitácora; aquí queda con su autor.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dispositivo = models.ForeignKey(
        Dispositivo, on_delete=models.PROTECT, related_name="movimientos"
    )
    tipo = models.CharField(max_length=12, choices=TipoMovimientoCelular.choices)
    motivo = models.CharField(max_length=MOTIVO_MAXIMO)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [models.Index(fields=["dispositivo", "creada_en"], name="mov_celular_disp")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoMovimientoCelular.values),
                name="mov_celular_tipo_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(motivo__regex=r"\S{3,}"), name="mov_celular_con_motivo"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} de {self.dispositivo_id}"
