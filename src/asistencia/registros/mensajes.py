"""Atender las dudas que llegan del celular (parte 6c; D-073, D-101).

La duda se aclara llamando a la persona desde el número de la empresa. Aquí
solo se deja constancia: quién la atendió, cuándo y qué se resolvió. Atender
no cambia ningún registro y no se deshace.
"""

from __future__ import annotations

import uuid

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction

from asistencia.auditoria.models import Bitacora
from asistencia.comun.texto import limpiar, tiene_palabra
from asistencia.registros.correcciones import empleado_con_candado
from asistencia.registros.models import COMENTARIO_MAXIMO, AtencionMensaje, MensajeDuda

YA_ATENDIDO = "Ese mensaje ya estaba atendido."


class AtencionInvalida(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""


class MensajeYaAtendido(AtencionInvalida):
    pass


def revisar_comentario(texto: str) -> str:
    comentario = limpiar(texto)
    # Como en Incidencias (D-098): al menos una palabra con letras.
    if not tiene_palabra(comentario):
        raise AtencionInvalida("Escribe qué se resolvió con al menos una palabra.")
    if len(comentario) > COMENTARIO_MAXIMO:
        raise AtencionInvalida(f"El comentario debe tener a lo más {COMENTARIO_MAXIMO} caracteres.")
    return comentario


@transaction.atomic
def marcar_atendido(
    mensaje_id: uuid.UUID, comentario: str, autor: User, ip: str | None = None
) -> AtencionMensaje:
    mensaje = MensajeDuda.objects.get(pk=mensaje_id)
    # Candado sobre la persona: la cuenta de la aplicación no puede bloquear
    # filas de tablas de solo inserción (pide permiso de UPDATE).
    empleado_con_candado(mensaje.empleado_id, bloquear=True)
    # Primero si ya está atendido: así no se pide corregir un comentario de más.
    if AtencionMensaje.objects.filter(mensaje=mensaje).exists():
        raise MensajeYaAtendido(YA_ATENDIDO)
    texto = revisar_comentario(comentario)
    try:
        with transaction.atomic():
            atencion = AtencionMensaje.objects.create(
                mensaje=mensaje, comentario=texto, autor=autor
            )
    except IntegrityError:  # la restricción única, por si algo se coló
        raise MensajeYaAtendido(YA_ATENDIDO) from None
    Bitacora.objects.create(
        actor=autor,
        accion="MENSAJE_ATENDIDO",
        objeto_tipo="MensajeDuda",
        objeto_id=str(mensaje.pk),
        detalle={"empleado": mensaje.empleado_id, "fecha": mensaje.fecha_local.isoformat()},
        ip=ip,
    )
    return atencion
