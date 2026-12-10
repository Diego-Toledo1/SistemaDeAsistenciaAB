from __future__ import annotations

import uuid
from typing import Any

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.comun.inmutable import SoloInsercion
from asistencia.seguridad import claves_app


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


class ContrasenaTemporal(models.Model):
    """Mientras exista, la cuenta solo puede poner su contraseña propia (D-041).

    La contraseña en sí vive, con su hash, en el usuario.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contrasena_temporal"
    )
    # El hash emitido: si la contraseña del usuario ya no es esa, la temporal no vale.
    hash_emitido = models.CharField(max_length=128, editable=False)
    vence_en = models.DateTimeField()
    usada_en = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"Contraseña temporal de {self.usuario}"


MOTIVO_MAXIMO = 200


class TipoMovimientoAdministrador(models.TextChoices):
    DESACTIVADO = "DESACTIVADO", "Desactivado"
    REACTIVADO = "REACTIVADO", "Reactivado"


class MovimientoAdministrador(SoloInsercion):
    """Historial de la cuenta: desactivar (panel) y reactivar (comando), con motivo
    (D-107, D-132). ``autor`` vacío: desde el servidor. El motivo no va a la bitácora."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="movimientos_admin"
    )
    tipo = models.CharField(max_length=12, choices=TipoMovimientoAdministrador.choices)
    motivo = models.CharField(max_length=MOTIVO_MAXIMO)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [models.Index(fields=["usuario", "creada_en"], name="mov_admin_usuario")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoMovimientoAdministrador.values),
                name="mov_admin_tipo_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(motivo__regex=r"\S{3,}"), name="mov_admin_con_motivo"
            ),
            models.CheckConstraint(
                condition=~models.Q(autor=models.F("usuario")), name="mov_admin_no_a_si_mismo"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} de {self.usuario_id}"


class AppCodigos(TOTPDevice):  # type: ignore[misc]  # django-otp no trae tipos
    """La app de códigos del segundo factor, con su clave cifrada en la base.

    Proxy de ``TOTPDevice`` (misma tabla): solo cambia cómo se lee y se guarda
    la clave. django-otp la carga por su etiqueta, así que verifica con esta.
    """

    key: str
    user_id: int

    class Meta:
        proxy = True

    @property
    def bin_key(self) -> bytes:
        return claves_app.descifrar(self.key, self.user_id)

    def save(self, *args: Any, **kwargs: Any) -> None:
        campos = kwargs.get("update_fields")
        if not claves_app.cifrada(self.key) and (campos is None or "key" in campos):
            self.key = claves_app.cifrar(self.key, self.user_id)
        super().save(*args, **kwargs)
