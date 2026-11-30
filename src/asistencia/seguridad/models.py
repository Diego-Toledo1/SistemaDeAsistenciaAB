from __future__ import annotations

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models


class LimiteIntentos(models.Model):
    """Momentos de los intentos recientes. La clave (IP, usuario) se guarda como hash."""

    ambito = models.CharField(max_length=30)
    clave_hash = models.CharField(max_length=64, editable=False)
    momentos = ArrayField(models.DateTimeField(), default=list)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ambito", "clave_hash"], name="limite_unico_por_clave")
        ]

    def __str__(self) -> str:
        return f"{self.ambito}: {len(self.momentos)}"


class CodigoRespaldo(models.Model):
    """Código de un solo uso para entrar sin la app del segundo factor (D-035)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="codigos_respaldo"
    )
    codigo_hash = models.CharField(max_length=64, editable=False)
    usado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "codigo_hash"], name="respaldo_unico_por_usuario"
            ),
            models.CheckConstraint(
                condition=models.Q(codigo_hash__regex=r"^[0-9a-f]{64}$"),
                name="respaldo_hash_sha256",
            ),
        ]

    def __str__(self) -> str:
        return f"Código de respaldo de {self.usuario}"
