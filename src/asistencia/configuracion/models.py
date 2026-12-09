"""Reglas de asistencia configurables y versionadas.

Cada cambio es una fila nueva con ``vigente_desde``; nunca se edita una
versión. Así un cambio no altera los días ya evaluados (controles-ab §6).
"""

from __future__ import annotations

import uuid
from datetime import date

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils import timezone

from asistencia.comun.inmutable import SoloInsercion
from asistencia.dominio.reglas import (
    MAX_DUDAS_POR_DIA,
    MAX_DURACION_COMIDA_MIN,
    MAX_ENTRE_CHECADAS_MIN,
    MAX_TOLERANCIA_MIN,
    ReglaComida,
    ReglasAsistencia,
)

REGLAS_COMIDA = [(r.value, f"Regla {r.value}") for r in ReglaComida]


class SinConfiguracion(LookupError):
    """No hay reglas vigentes para la fecha pedida."""


# En la misma fecha vale la creada al último (D-130): así se corrige una versión
# sin borrarla. El servicio garantiza que ``creada_en`` siempre crezca.
ORDEN_REGLAS = ("vigente_desde", "creada_en")


class ConfiguracionReglas(SoloInsercion):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vigente_desde = models.DateField()
    tolerancia_entrada_min = models.PositiveSmallIntegerField()
    dias_laborales = ArrayField(models.PositiveSmallIntegerField(), size=7)
    regla_comida = models.CharField(max_length=2, choices=REGLAS_COMIDA)
    duracion_comida_min = models.PositiveSmallIntegerField()
    tolerancia_comida_min = models.PositiveSmallIntegerField()
    minutos_entre_checadas = models.PositiveSmallIntegerField()
    dudas_por_dia = models.PositiveSmallIntegerField()
    festivos = ArrayField(models.DateField(), default=list, blank=True)
    motivo = models.TextField()
    # Nulo solo en la versión inicial sembrada por la migración.
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = [f"-{c}" for c in ORDEN_REGLAS]
        get_latest_by = list(ORDEN_REGLAS)
        indexes = [models.Index(fields=list(ORDEN_REGLAS), name="config_vigente_orden")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tolerancia_entrada_min__lte=MAX_TOLERANCIA_MIN),
                name="config_tolerancia_entrada_rango",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    duracion_comida_min__gte=1, duracion_comida_min__lte=MAX_DURACION_COMIDA_MIN
                ),
                name="config_duracion_comida_rango",
            ),
            models.CheckConstraint(
                condition=models.Q(tolerancia_comida_min__lt=models.F("duracion_comida_min")),
                name="config_tolerancia_comida_rango",
            ),
            models.CheckConstraint(
                condition=models.Q(minutos_entre_checadas__lte=MAX_ENTRE_CHECADAS_MIN),
                name="config_entre_checadas_rango",
            ),
            models.CheckConstraint(
                condition=models.Q(dudas_por_dia__lte=MAX_DUDAS_POR_DIA),
                name="config_dudas_por_dia_rango",
            ),
            models.CheckConstraint(
                condition=models.Q(regla_comida__in=[r.value for r in ReglaComida]),
                name="config_regla_comida_valida",
            ),
        ]

    def __str__(self) -> str:
        return f"Reglas vigentes desde {self.vigente_desde}"

    def a_dominio(self) -> ReglasAsistencia:
        """Convierte a reglas del dominio; valida rangos (lanza ``ReglasInvalidas``)."""
        return ReglasAsistencia(
            tolerancia_entrada_min=self.tolerancia_entrada_min,
            dias_laborales=frozenset(self.dias_laborales),
            regla_comida=ReglaComida(self.regla_comida),
            duracion_comida_min=self.duracion_comida_min,
            tolerancia_comida_min=self.tolerancia_comida_min,
            minutos_entre_checadas=self.minutos_entre_checadas,
            dudas_por_dia=self.dudas_por_dia,
            festivos=frozenset(self.festivos),
        )

    def save(self, *args: object, **kwargs: object) -> None:
        self.a_dominio()  # no se guarda una configuración incoherente
        super().save(*args, **kwargs)


def reglas_vigentes(fecha: date) -> ReglasAsistencia:
    config: ConfiguracionReglas | None = (
        ConfiguracionReglas.objects.filter(vigente_desde__lte=fecha)
        .order_by(*(f"-{c}" for c in ORDEN_REGLAS))
        .first()
    )
    if config is None:
        raise SinConfiguracion(f"No hay reglas vigentes para {fecha}.")
    return config.a_dominio()
