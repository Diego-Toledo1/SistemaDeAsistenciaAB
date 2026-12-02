"""Empleados, horarios y vacaciones."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from asistencia.catalogos.models import Empresa, Puesto
from asistencia.comun.inmutable import SoloInsercion
from asistencia.dominio.evaluacion import Horario as HorarioDominio
from asistencia.dominio.evaluacion import HorarioInvalido
from asistencia.dominio.identificacion import LONGITUD_MAXIMA, normalizar_nombre
from asistencia.dominio.tiempo import edad_en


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


class Genero(models.TextChoices):
    MUJER = "MUJER", "Mujer"
    HOMBRE = "HOMBRE", "Hombre"
    SIN_ESPECIFICAR = "SIN_ESPECIFICAR", "Sin especificar"


class Empleado(models.Model):
    nombre_completo = models.CharField(max_length=LONGITUD_MAXIMA)
    # Sin unique: los homónimos están pendientes de definir (P-002).
    nombre_normalizado = models.CharField(max_length=LONGITUD_MAXIMA, db_index=True, editable=False)
    tipo = models.CharField(max_length=10, choices=TipoEmpleado.choices)
    # La empresa es de la persona, no del lugar (D-078).
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="empleados")
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="empleados")
    # Datos personales (D-066, D-071): opcionales, para no inventarlos si faltan.
    telefono = models.CharField(
        max_length=10,
        blank=True,
        validators=[RegexValidator(r"^[0-9]{10}\Z", "Escribe los 10 dígitos, sin espacios.")],
    )
    fecha_nacimiento = models.DateField(null=True, blank=True)
    genero = models.CharField(max_length=20, choices=Genero.choices, default=Genero.SIN_ESPECIFICAR)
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
            models.CheckConstraint(
                condition=models.Q(genero__in=Genero.values), name="empleado_genero_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(telefono="") | models.Q(telefono__regex=r"^[0-9]{10}$"),
                name="empleado_telefono_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(fecha_nacimiento__isnull=True)
                | models.Q(fecha_nacimiento__lt=models.F("fecha_alta")),
                name="empleado_nace_antes_de_alta",
            ),
        ]

    def __str__(self) -> str:
        return self.nombre_completo

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.nombre_normalizado = normalizar_nombre(self.nombre_completo)
        super().save(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        if self.pk is None:
            return
        # Las vacaciones vigentes deben quedar dentro del periodo del empleado.
        vigentes = self.vacaciones.filter(cancelacion__isnull=True)
        fuera = vigentes.filter(primer_dia__lt=self.fecha_alta)
        if self.fecha_baja is not None:
            fuera = fuera | vigentes.filter(ultimo_dia__gt=self.fecha_baja)
        if fuera.exists():
            raise ValidationError(
                "Hay vacaciones vigentes fuera de las fechas de ingreso y baja: cancélalas antes."
            )

    def edad_en(self, fecha: date) -> int | None:
        return None if self.fecha_nacimiento is None else edad_en(self.fecha_nacimiento, fecha)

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


class Vacaciones(SoloInsercion):
    """Vacaciones que registra un administrador (D-072).

    De solo inserción porque deciden si un día es falta: no se editan; se
    cancelan aparte, con autor y fecha. Se crean con ``personal.servicios``,
    que impide que se crucen.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="vacaciones")
    primer_dia = models.DateField()
    ultimo_dia = models.DateField()
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-primer_dia"]
        indexes = [models.Index(fields=["empleado", "primer_dia"], name="vacaciones_empleado_dia")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ultimo_dia__gte=models.F("primer_dia")),
                name="vacaciones_fechas_en_orden",
            )
        ]

    def __str__(self) -> str:
        return f"{self.primer_dia} a {self.ultimo_dia}"


class CancelacionVacaciones(SoloInsercion):
    vacaciones = models.OneToOneField(
        Vacaciones, on_delete=models.PROTECT, primary_key=True, related_name="cancelacion"
    )
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    def __str__(self) -> str:
        return f"Cancelación de {self.vacaciones_id}"
