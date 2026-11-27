"""Empleados y horarios."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models

from asistencia.catalogos.models import Puesto
from asistencia.dominio.evaluacion import Horario as HorarioDominio
from asistencia.dominio.evaluacion import HorarioInvalido
from asistencia.dominio.identificacion import LONGITUD_MAXIMA, normalizar_nombre


class Horario(models.Model):
    """Hora de entrada y duración de la jornada. Solo turnos de día (D-026).

    Los días laborales son globales y vienen de ``ConfiguracionReglas``.
    """

    nombre = models.CharField(max_length=100, unique=True)
    hora_entrada = models.TimeField()
    duracion_min = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["hora_entrada"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(duracion_min__gt=0, duracion_min__lte=1440),
                name="horario_duracion_valida",
            )
        ]

    def __str__(self) -> str:
        return self.nombre

    def clean(self) -> None:
        try:
            self.a_dominio()
        except HorarioInvalido as e:
            raise ValidationError(str(e)) from e

    def a_dominio(self) -> HorarioDominio:
        return HorarioDominio(hora_entrada=self.hora_entrada, duracion_min=self.duracion_min)


class TipoEmpleado(models.TextChoices):
    GUARDIA = "GUARDIA", "Guardia"
    LIMPIEZA = "LIMPIEZA", "Limpieza"


class Empleado(models.Model):
    nombre_completo = models.CharField(max_length=LONGITUD_MAXIMA)
    # Sin unique: los homónimos están pendientes de definir (P-002).
    nombre_normalizado = models.CharField(max_length=LONGITUD_MAXIMA, db_index=True, editable=False)
    tipo = models.CharField(max_length=10, choices=TipoEmpleado.choices)
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="empleados")
    fecha_alta = models.DateField()
    fecha_baja = models.DateField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nombre_completo"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fecha_baja__isnull=True)
                | models.Q(fecha_baja__gte=models.F("fecha_alta")),
                name="empleado_baja_despues_de_alta",
            ),
            models.CheckConstraint(
                condition=~models.Q(nombre_normalizado=""), name="empleado_nombre_no_vacio"
            ),
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoEmpleado.values), name="empleado_tipo_valido"
            ),
        ]

    def __str__(self) -> str:
        return self.nombre_completo

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.nombre_normalizado = normalizar_nombre(self.nombre_completo)
        super().save(*args, **kwargs)

    def activo_en(self, fecha: date) -> bool:
        return self.fecha_alta <= fecha and (self.fecha_baja is None or fecha <= self.fecha_baja)


class AsignacionHorario(models.Model):
    """Historial de horarios: cambiar de horario no recalcula días pasados."""

    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="horarios")
    horario = models.ForeignKey(Horario, on_delete=models.PROTECT, related_name="asignaciones")
    vigente_desde = models.DateField()

    class Meta:
        ordering = ["empleado", "-vigente_desde"]
        constraints = [
            models.UniqueConstraint(
                fields=["empleado", "vigente_desde"], name="asignacion_unica_por_fecha"
            )
        ]

    def __str__(self) -> str:
        return f"{self.empleado} desde {self.vigente_desde}"
