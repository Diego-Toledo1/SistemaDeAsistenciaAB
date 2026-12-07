"""Dudas que el personal envía desde el celular del puesto (D-063, D-073, D-101).

Una duda no cambia ningún registro: se aclara llamando desde el número de la
empresa. Solo se envía entre la entrada y la salida del día, hasta el límite
configurado por persona y día. El texto es dato personal: nunca va a los logs.
"""

from __future__ import annotations

import logging
import unicodedata
import uuid
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from asistencia.comun.texto import tiene_palabra
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import Empleado
from asistencia.registros import servicios
from asistencia.registros.models import DUDA_MAXIMO, MensajeDuda

logger = logging.getLogger(__name__)

# Lo que el texto puede traer y PostgreSQL no guarda o no se ve: controles,
# formato invisible, mitades de pares sustitutos y caracteres sin asignar.
_INVISIBLES = {"Cc", "Cf", "Cs", "Co", "Cn"}
_RESTRICCION_SOLICITUD = "registros_mensajeduda_id_solicitud_key"


class DudaNoPermitida(servicios.ErrorDeChecada):
    """No tiene entrada hoy, ya registró su salida o cambió el día."""


class DudaInvalida(servicios.ErrorDeChecada):
    """El texto no dice nada (vacío, solo números o signos) o es muy largo."""


class LimiteDeDudas(servicios.ErrorDeChecada):
    def __init__(self, limite: int) -> None:
        super().__init__(limite)
        self.limite = limite


@dataclass(frozen=True)
class DudaEnviada:
    mensaje: MensajeDuda
    repetida: bool


@sensitive_variables()
def revisar_texto(texto: str) -> str:
    # Los saltos de línea y tabuladores son controles, pero separan palabras.
    limpio = "".join(
        " " if c.isspace() else c
        for c in texto
        if c.isspace() or unicodedata.category(c) not in _INVISIBLES
    )
    limpio = " ".join(limpio.split())
    # Como el motivo de una corrección (D-098): al menos una palabra con letras.
    if not tiene_palabra(limpio) or len(limpio) > DUDA_MAXIMO:
        raise DudaInvalida
    return limpio


@sensitive_variables()
def enviar_duda(
    dispositivo: Dispositivo, ficha: str, texto: str, id_solicitud: uuid.UUID
) -> DudaEnviada:
    """Guarda la duda. Lanza ``ErrorDeChecada`` si no guarda nada."""
    limpio = revisar_texto(texto)
    servicios.leer_ficha_duda(dispositivo, ficha, max_age=None)
    try:
        with transaction.atomic():
            return _enviar(dispositivo, ficha, limpio, id_solicitud)
    except IntegrityError as error:
        diagnostico = getattr(error.__cause__, "diag", None)
        restriccion = getattr(diagnostico, "constraint_name", None)
        if restriccion != _RESTRICCION_SOLICITUD:
            # Sin el mensaje original: PostgreSQL incluye la fila, con el texto.
            logger.error("La base rechazó una duda (restricción=%s)", restriccion)
            raise servicios.FalloAlGuardar from None
        # La misma solicitud llegó a la vez desde otro celular o para otra persona.
        logger.warning("Duda rechazada por la base (celular=%s)", dispositivo.pk)
        raise servicios.SolicitudInvalida from None


@sensitive_variables()
def _enviar(
    dispositivo: Dispositivo, ficha: str, texto: str, id_solicitud: uuid.UUID
) -> DudaEnviada:
    # Se relee bloqueado: pudo revocarse después de que empezó la petición.
    celular = (
        Dispositivo.objects.select_for_update(of=("self",), no_key=True)
        .select_related("puesto")
        .filter(pk=dispositivo.pk, revocado_en__isnull=True, puesto__activo=True)
        .first()
    )
    if celular is None:
        raise servicios.CelularNoValido
    empleado_id, dia = servicios.leer_ficha_duda(celular, ficha, max_age=None)
    # Dos envíos a la vez no pasan juntos el límite.
    empleado = Empleado.objects.select_for_update(no_key=True).filter(pk=empleado_id).first()
    if empleado is None:
        raise servicios.EmpleadoNoActivo

    # Antes de ver si la ficha venció: el reintento de algo que sí se guardó lo confirma.
    anterior = MensajeDuda.objects.filter(id_solicitud=id_solicitud).first()
    if anterior is not None:
        if (anterior.dispositivo_id, anterior.empleado_id, anterior.texto) != (
            celular.pk,
            empleado_id,
            texto,
        ):
            raise servicios.SolicitudInvalida
        return DudaEnviada(anterior, repetida=True)
    servicios.leer_ficha_duda(
        celular,
        ficha,
        max_age=settings.CELULAR_DUDA_SEGUNDOS + settings.CELULAR_FICHA_SEGUNDOS,
    )

    ahora = timezone.now()
    hoy = fecha_local(ahora, ZoneInfo(celular.puesto.zona_horaria))
    if hoy != dia:  # pasó la medianoche del puesto mientras escribía
        raise DudaNoPermitida
    if not empleado.activo_en(hoy):
        raise servicios.EmpleadoNoActivo
    if not servicios.en_jornada(empleado_id, hoy):
        raise DudaNoPermitida
    limite = servicios.dudas_por_dia(hoy)
    if not limite:
        raise DudaNoPermitida
    if servicios.dudas_enviadas(empleado_id, hoy) >= limite:
        raise LimiteDeDudas(limite)
    mensaje = MensajeDuda.objects.create(
        empleado=empleado,
        dispositivo=celular,
        puesto=celular.puesto,
        zona_horaria=celular.puesto.zona_horaria,
        enviado_en=ahora,
        fecha_local=hoy,
        texto=texto,
        id_solicitud=id_solicitud,
    )
    return DudaEnviada(mensaje, repetida=False)
