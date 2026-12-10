"""Verificación obligatoria antes de exportar un reporte (parte 9b, P-007, D-139).

Una verificación es de un administrador y de un reporte (empresa, lugar y
periodo). Guarda lo que el servidor necesita para decidir, sin confiar en el
navegador: desde cuándo cuentan los 60 segundos, si llegó al final del
documento, qué anomalías marcó como revisadas y el contenido que vio (huella).
La confirmación final queda además en la bitácora.

No es de solo inserción: sus marcas avanzan mientras se revisa. Una vez
confirmada ya no cambia (lo cuida ``reportes.verificacion``).
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from asistencia.catalogos.models import Empresa
from asistencia.comun.inmutable import SoloInsercion

NIVELES = ("zona", "ciudad", "servicio")
PERIODOS = ("DIARIO", "SEMANAL", "MENSUAL", "ANUAL")


class VerificacionReporte(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="+")
    nivel = models.CharField(max_length=10)
    lugar_id = models.PositiveIntegerField()
    periodo = models.CharField(max_length=10)
    desde = models.DateField()  # primer día del periodo pedido
    creada_en = models.DateTimeField(default=timezone.now, editable=False)
    # Desde aquí cuentan los 60 s; vuelve a empezar si cambia el contenido o al retomarla.
    contando_desde = models.DateTimeField(default=timezone.now)
    huella = models.CharField(max_length=80)  # contenido que se está verificando
    recorrido_en = models.DateTimeField(null=True, blank=True)  # llegó al final
    # Última vez que se abrió la página, se marcó o se llegó al final.
    actividad_en = models.DateTimeField(default=timezone.now)
    # Empleado (texto) -> claves de las anomalías que marcó como revisadas.
    revisadas = models.JSONField(default=dict, blank=True)
    confirmada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creada_en"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(nivel__in=NIVELES), name="verificacion_nivel_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(periodo__in=PERIODOS), name="verificacion_periodo_valido"
            ),
            # Confirmada solo si llegó al final (lo demás lo guarda la bitácora).
            models.CheckConstraint(
                condition=models.Q(confirmada_en__isnull=True)
                | models.Q(recorrido_en__isnull=False),
                name="verificacion_confirmada_con_recorrido",
            ),
            # Una sola en curso por administrador y reporte: retomarla, no duplicarla.
            models.UniqueConstraint(
                fields=["autor", "empresa", "nivel", "lugar_id", "periodo", "desde"],
                condition=models.Q(confirmada_en__isnull=True),
                name="verificacion_una_en_curso",
            ),
        ]

    def __str__(self) -> str:
        return f"Verificación {self.periodo} {self.desde} de {self.autor_id}"


class ContrasenaMensual(SoloInsercion):
    """La contraseña de los reportes exportados en un mes (D-134, D-143, D-145).

    Se genera la primera vez que se necesita y no cambia. Se guarda cifrada con
    AES-256-GCM y una llave que vive fuera de la base (``REPORTES_LLAVE``); el
    mes y la versión van como dato asociado, así que no sirve para otro mes.
    Si la llave se pierde, un administrador pide un reemplazo: una fila nueva
    con la versión siguiente (la original es la 1). Vale la más reciente.
    """

    id = models.BigAutoField(primary_key=True)
    año = models.PositiveSmallIntegerField()
    mes = models.PositiveSmallIntegerField()
    version = models.PositiveSmallIntegerField(default=1)
    nonce = models.BinaryField(max_length=12)
    cifrada = models.BinaryField(max_length=128)
    creada_en = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["año", "mes", "version"], name="contrasena_una_por_version"
            ),
            models.CheckConstraint(
                condition=models.Q(mes__gte=1, mes__lte=12), name="contrasena_mes_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="contrasena_version_valida"
            ),
        ]

    def __str__(self) -> str:
        return f"Contraseña de {self.mes}/{self.año} (versión {self.version})"
