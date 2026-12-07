"""Checadas y correcciones: evidencia laboral (LFT arts. 804 y 805).

Ambas tablas son de solo inserción. La hora la pone el servidor. Una
corrección nunca toca la checada original: se guarda aparte, con autor,
fecha y motivo.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Puesto
from asistencia.comun.inmutable import SoloInsercion
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.jornada import TipoChecada
from asistencia.personal.models import Empleado

TIPOS_CHECADA = [(t.value, t.value.replace("_", " ").capitalize()) for t in TipoChecada]
VALORES_CHECADA = [t.value for t in TipoChecada]


class Checada(SoloInsercion):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="checadas")
    dispositivo = models.ForeignKey(Dispositivo, on_delete=models.PROTECT, related_name="checadas")
    # Copia del puesto al momento de checar: si el empleado cambia de puesto,
    # el registro conserva dónde checó.
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="checadas")
    # D-028. Se decide al checar: si el empleado cambia de puesto, no se recalcula.
    # Sin valor por omisión: quien registra debe decirlo.
    fuera_de_puesto = models.BooleanField()
    # Zona del puesto al checar (D-046): la del catálogo puede corregirse después.
    zona_horaria = models.CharField(max_length=40, choices=ZONAS_HORARIAS_MX)
    tipo = models.CharField(max_length=20, choices=TIPOS_CHECADA)
    registrada_en = models.DateTimeField(default=timezone.now, editable=False)
    # Fecha local del puesto al checar; permite la restricción de unicidad.
    fecha_local = models.DateField(editable=False)
    latitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    precision_m = models.PositiveIntegerField(null=True, blank=True)
    # Lo que reporta el celular; solo informativo, nunca se usa para calcular.
    hora_dispositivo = models.DateTimeField(null=True, blank=True)
    # Idempotencia ante doble toque o reintento de red.
    id_solicitud = models.UUIDField(unique=True)

    class Meta:
        ordering = ["registrada_en"]
        indexes = [models.Index(fields=["empleado", "fecha_local"])]
        constraints = [
            models.UniqueConstraint(
                fields=["empleado", "fecha_local", "tipo"], name="checada_una_por_tipo_y_dia"
            ),
            models.CheckConstraint(
                condition=models.Q(tipo__in=VALORES_CHECADA), name="checada_tipo_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(zona_horaria__in=[z for z, _ in ZONAS_HORARIAS_MX]),
                name="checada_zona_horaria_permitida",
            ),
            models.CheckConstraint(
                condition=models.Q(latitud__isnull=True, longitud__isnull=True)
                | models.Q(
                    latitud__gte=-90, latitud__lte=90, longitud__gte=-180, longitud__lte=180
                ),
                name="checada_ubicacion_valida",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} {self.registrada_en:%Y-%m-%d %H:%M}"


class AccionCorreccion(models.TextChoices):
    AJUSTAR_HORA = "AJUSTAR_HORA", "Ajustar hora"
    AGREGAR = "AGREGAR", "Agregar checada faltante"
    ANULAR = "ANULAR", "Anular checada"


# Ajustar o anular apuntan a una checada original o a un registro manual, nunca a
# las dos, y no llevan los datos propios de un registro manual.
_CORRIGE_UNA = (
    models.Q(checada__isnull=False, correccion_corregida__isnull=True)
    | models.Q(checada__isnull=True, correccion_corregida__isnull=False)
) & models.Q(
    tipo__isnull=True,
    puesto__isnull=True,
    zona_horaria__isnull=True,
    fuera_de_puesto__isnull=True,
    ubicacion_texto="",
)


class Correccion(SoloInsercion):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    accion = models.CharField(max_length=20, choices=AccionCorreccion.choices)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="correcciones")
    checada = models.ForeignKey(
        Checada, on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones"
    )
    tipo = models.CharField(max_length=20, choices=TIPOS_CHECADA, null=True, blank=True)  # noqa: DJ001 (NULL = no aplica, lo exige la restricción)
    instante_corregido = models.DateTimeField(null=True, blank=True)
    # Al ajustar o anular un registro manual (D-088): el AGREGAR que se corrige.
    correccion_corregida = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="correcciones"
    )
    # Registro manual (D-051, D-067): dónde, en qué zona y si fue fuera de su
    # puesto, para el cálculo y los reportes. Solo en AGREGAR.
    puesto = models.ForeignKey(
        Puesto, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    zona_horaria = models.CharField(  # noqa: DJ001 (NULL = no aplica, lo exige la restricción)
        max_length=40, choices=ZONAS_HORARIAS_MX, null=True, blank=True
    )
    fuera_de_puesto = models.BooleanField(null=True, blank=True)
    ubicacion_texto = models.CharField(max_length=300, blank=True, default="")
    motivo = models.TextField()
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["creada_en"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(motivo__regex=r"\S{3,}"), name="correccion_motivo_obligatorio"
            ),
            models.CheckConstraint(
                condition=models.Q(accion__in=AccionCorreccion.values),
                name="correccion_accion_valida",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        accion=AccionCorreccion.AJUSTAR_HORA,
                        instante_corregido__isnull=False,
                    )
                    & _CORRIGE_UNA
                    | models.Q(
                        accion=AccionCorreccion.AGREGAR,
                        checada__isnull=True,
                        correccion_corregida__isnull=True,
                        instante_corregido__isnull=False,
                        # ``__in`` con NULL da NULL y el CHECK lo dejaría pasar.
                        tipo__isnull=False,
                        tipo__in=VALORES_CHECADA,
                        puesto__isnull=False,
                        zona_horaria__isnull=False,
                        zona_horaria__in=[z for z, _ in ZONAS_HORARIAS_MX],
                        fuera_de_puesto__isnull=False,
                        ubicacion_texto__regex=r"\S{3,}",
                    )
                    | models.Q(
                        accion=AccionCorreccion.ANULAR,
                        instante_corregido__isnull=True,
                    )
                    & _CORRIGE_UNA
                ),
                name="correccion_campos_segun_accion",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.accion} por {self.autor_id} el {self.creada_en:%Y-%m-%d}"


# Revisión de incidencias (parte 5c). Valores fijos: la migración los copia.
INCIDENCIAS_REVISABLES = [
    "FALTA",
    "RETARDO",
    "SALIDA_FALTANTE",
    "COMIDA_SIN_MARCAR",
    "COMIDA_SIN_REGRESO",
    "COMIDA_CORTA",
    "COMIDA_LARGA",
    "FUERA_DE_PUESTO",
    "CHECO_EN_VACACIONES",
    "SECUENCIA_INCOMPLETA",
    "HORAS_DESORDENADAS",
    "FUERA_DEL_PERIODO",
    "CHECADA_SUSTITUIDA",
]
COMENTARIO_MAXIMO = 200


class RevisionIncidencia(SoloInsercion):
    """Un administrador revisó una incidencia que el sistema calculó.

    Revisar no cambia ninguna checada ni el cálculo: solo deja constancia de
    quién la revisó, cuándo y con qué comentario. Una por incidencia y día.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateField()  # día local del empleado, en la zona de su puesto
    incidencia = models.CharField(max_length=30)
    comentario = models.CharField(max_length=COMENTARIO_MAXIMO)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-fecha"]
        constraints = [
            models.UniqueConstraint(
                fields=["empleado", "fecha", "incidencia"], name="revision_una_por_incidencia"
            ),
            models.CheckConstraint(
                condition=models.Q(incidencia__in=INCIDENCIAS_REVISABLES),
                name="revision_incidencia_conocida",
            ),
            models.CheckConstraint(
                condition=models.Q(comentario__regex=r"\S{3,}"),
                name="revision_comentario_obligatorio",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.incidencia} {self.fecha} revisada por {self.autor_id}"


DUDA_MAXIMO = 300


class MensajeDuda(SoloInsercion):
    """Duda que una persona envía desde el celular del puesto (D-063, D-073, D-101).

    No cambia ningún registro. Se aclara llamando desde el número de la
    empresa; la atención se guarda aparte. El texto es dato personal: no va a
    los logs ni a la bitácora.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="+")
    dispositivo = models.ForeignKey(Dispositivo, on_delete=models.PROTECT, related_name="+")
    # Copia del puesto y su zona al enviar, como en las checadas.
    puesto = models.ForeignKey(Puesto, on_delete=models.PROTECT, related_name="+")
    zona_horaria = models.CharField(max_length=40, choices=ZONAS_HORARIAS_MX)
    enviado_en = models.DateTimeField(default=timezone.now, editable=False)
    fecha_local = models.DateField(editable=False)
    texto = models.CharField(max_length=DUDA_MAXIMO)
    # El mismo envío repetido (señal cortada) no crea otro mensaje.
    id_solicitud = models.UUIDField(unique=True)

    class Meta:
        ordering = ["-enviado_en"]
        indexes = [models.Index(fields=["empleado", "fecha_local"], name="duda_empleado_dia")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(texto__regex=r"\S{3,}"), name="duda_texto_obligatorio"
            ),
            models.CheckConstraint(
                condition=models.Q(zona_horaria__in=[z for z, _ in ZONAS_HORARIAS_MX]),
                name="duda_zona_horaria_permitida",
            ),
        ]

    def __str__(self) -> str:
        return f"Duda de {self.empleado_id} del {self.fecha_local}"


class AtencionMensaje(SoloInsercion):
    """Un administrador atendió una duda: llamó a la persona (D-073, D-101).

    Una por mensaje, con comentario obligatorio de qué se resolvió. No se
    deshace. Va a la bitácora sin el comentario ni el texto de la duda.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mensaje = models.OneToOneField(MensajeDuda, on_delete=models.PROTECT, related_name="atencion")
    comentario = models.CharField(max_length=COMENTARIO_MAXIMO)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(comentario__regex=r"\S{3,}"),
                name="atencion_comentario_obligatorio",
            ),
        ]

    def __str__(self) -> str:
        return f"Mensaje {self.mensaje_id} atendido por {self.autor_id}"
