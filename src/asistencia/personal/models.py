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

    Los días laborales son globales y vienen de ``ConfiguracionReglas``. Las horas
    de un horario que ya se asignó no se cambian (D-124): cambiarían días pasados.
    Uno inactivo ya no se ofrece para asignar; quien lo tiene lo conserva.
    """

    nombre = models.CharField(max_length=100, unique=True)
    hora_entrada = models.TimeField()
    duracion_min = models.PositiveSmallIntegerField()
    activo = models.BooleanField(default=True)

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


# Orden del historial de horario: por fecha y, en la misma fecha, vale la creada después.
# En la misma fecha vale la creada después. Por ``id`` y no por la hora de
# creación: el candado por empleado los hace crecientes, y no depende del reloj.
ORDEN_HORARIO = ("vigente_desde", "id")


class AsignacionHorario(SoloInsercion):
    """Horario de la persona desde una fecha (D-124), como el historial de puesto.

    Cambiar de horario no recalcula los días anteriores a la fecha. No se
    editan: un error se corrige con otra asignación de la misma fecha, y vale
    la creada después (``ORDEN_HORARIO``).
    """

    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="horarios")
    horario = models.ForeignKey(Horario, on_delete=models.PROTECT, related_name="asignaciones")
    vigente_desde = models.DateField()
    # Vacío en las anteriores a la parte de Horarios.
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True
    )
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["empleado", *ORDEN_HORARIO]
        indexes = [
            models.Index(fields=["empleado", "vigente_desde"], name="asig_horario_empleado_dia")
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


class AsignacionPuesto(SoloInsercion):
    """Puesto de la persona desde una fecha (D-106, D-112).

    Con él se calcula cada día en la zona horaria del puesto que tenía ese día.
    ``Empleado.puesto`` es el puesto actual: el de la asignación más reciente.
    No se editan: un error se corrige con otra asignación de la misma fecha,
    y vale la creada después.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="puestos")
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="asignaciones")
    vigente_desde = models.DateField()
    # Vacío solo en las que se crearon al migrar, a partir de los datos existentes.
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True
    )
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["empleado", "vigente_desde", "creada_en"]
        indexes = [
            models.Index(fields=["empleado", "vigente_desde"], name="asig_puesto_empleado_dia")
        ]

    def __str__(self) -> str:
        return f"{self.empleado_id} en {self.puesto_id} desde {self.vigente_desde}"


class TipoMovimiento(models.TextChoices):
    ALTA = "ALTA", "Alta"
    DATOS = "DATOS", "Cambio de datos"
    BAJA = "BAJA", "Baja"
    BAJA_DESHECHA = "BAJA_DESHECHA", "Baja deshecha"
    CAMBIO_PUESTO = "CAMBIO_PUESTO", "Cambio de puesto"
    CAMBIO_HORARIO = "CAMBIO_HORARIO", "Cambio de horario"
    # D-155: la fecha es la de ingreso nueva; la anterior queda en la bitácora.
    CAMBIO_INGRESO = "CAMBIO_INGRESO", "Corrección de fecha de ingreso"
    # P-019 (parte 7c): la fecha es el día de trabajo; vale la última del día.
    FALTA_MARCADA = "FALTA_MARCADA", "Falta marcada"
    FALTA_QUITADA = "FALTA_QUITADA", "Falta quitada"
    FALTA_DESHECHA = "FALTA_DESHECHA", "Ajuste de falta deshecho"


MOTIVO_MOVIMIENTO_MAXIMO = 200
# Los que piden motivo (D-113).
CON_MOTIVO = (
    TipoMovimiento.BAJA,
    TipoMovimiento.BAJA_DESHECHA,
    TipoMovimiento.CAMBIO_PUESTO,
    TipoMovimiento.CAMBIO_HORARIO,
    TipoMovimiento.CAMBIO_INGRESO,
    TipoMovimiento.FALTA_MARCADA,
    TipoMovimiento.FALTA_QUITADA,
    TipoMovimiento.FALTA_DESHECHA,
)
# Ajustes de falta de un día (P-019): siempre llevan fecha.
AJUSTES_FALTA = (
    TipoMovimiento.FALTA_MARCADA,
    TipoMovimiento.FALTA_QUITADA,
    TipoMovimiento.FALTA_DESHECHA,
)


class MovimientoEmpleado(SoloInsercion):
    """Historial de la persona: alta, cambios de datos, bajas y cambios de puesto.

    De él sale "Cambios recientes" del Inicio (D-115). El motivo no va a la
    bitácora (puede traer datos personales); aquí queda con su autor.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="movimientos")
    tipo = models.CharField(max_length=20, choices=TipoMovimiento.choices)
    # La fecha en que vale (ingreso, baja, cambio de puesto); vacía en un cambio de datos.
    fecha = models.DateField(null=True, blank=True)
    # Solo en una corrección de ingreso: la fecha que tenía antes. Hacia atrás, los
    # días de ``fecha`` al anterior a ``fecha_anterior`` son "por corrección" (D-157).
    fecha_anterior = models.DateField(null=True, blank=True)
    motivo = models.CharField(max_length=MOTIVO_MOVIMIENTO_MAXIMO, blank=True)
    # Qué campos cambiaron, sin sus valores.
    campos = models.JSONField(default=list, blank=True)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [
            models.Index(fields=["creada_en"], name="movimiento_creado"),
            models.Index(fields=["empleado", "fecha"], name="movimiento_empleado_fecha"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(tipo__in=TipoMovimiento.values),
                name="movimiento_tipo_valido",
            ),
            models.CheckConstraint(
                condition=~models.Q(tipo__in=[t.value for t in CON_MOTIVO])
                | models.Q(motivo__regex=r"\S{3,}"),
                name="movimiento_motivo_obligatorio",
            ),
            models.CheckConstraint(
                condition=~models.Q(tipo__in=[t.value for t in AJUSTES_FALTA])
                | models.Q(fecha__isnull=False),
                name="movimiento_ajuste_falta_con_fecha",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} de {self.empleado_id}"
