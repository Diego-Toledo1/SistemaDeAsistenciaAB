"""Marcar, quitar y deshacer la falta de un día desde el panel (parte 7c, P-019).

Nada se edita ni se borra: cada decisión es un movimiento nuevo en el historial
de la persona (``MovimientoEmpleado``), con autor, motivo y la hora que pone el
servidor, y vale la última del día (D-121). Va a la bitácora sin el motivo.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.dominio.evaluacion import (
    AccionFalta,
    AjusteFalta,
    Incidencia,
    SituacionDia,
    acciones_falta,
)
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.empleados import DatosInvalidos, revisar_motivo
from asistencia.personal.models import (
    AJUSTES_FALTA,
    Empleado,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.registros.calculo import (
    DiaEmpleado,
    ajustes_de_falta,
    evaluar_periodo,
    zona_en,
)
from asistencia.registros.correcciones import empleado_con_candado

# Un doble envío llega en segundos (igual que en altas y bajas).
_VENTANA_DOBLE_ENVIO = timedelta(minutes=2)
_TIPO = {
    AccionFalta.MARCAR: TipoMovimiento.FALTA_MARCADA,
    AccionFalta.QUITAR: TipoMovimiento.FALTA_QUITADA,
    AccionFalta.DESHACER: TipoMovimiento.FALTA_DESHECHA,
}
_BITACORA = {
    AccionFalta.MARCAR: "FALTA_MARCADA",
    AccionFalta.QUITAR: "FALTA_QUITADA",
    AccionFalta.DESHACER: "FALTA_DESHECHA",
}
CAMBIO_EN_MEDIO = (
    "Ese día cambió mientras lo veías (quizá otro administrador lo ajustó). Revisa cómo"
    " quedó antes de seguir."
)


class FaltaInvalida(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""

    def __init__(self, mensaje: str, campo: str = "") -> None:
        super().__init__(mensaje)
        self.campo = campo


class FaltaYaGuardada(FaltaInvalida):
    """Doble envío: la misma decisión ya se había guardado."""


def ajuste_vigente(empleado_id: int, fecha: date) -> AjusteFalta | None:
    return ajustes_de_falta([empleado_id], fecha, fecha).get((empleado_id, fecha))


def ultimo_ajuste(empleado_id: int, fecha: date) -> MovimientoEmpleado | None:
    """El último ajuste guardado de ese día, deshecho incluido."""
    ultimo: MovimientoEmpleado | None = (
        MovimientoEmpleado.objects.filter(
            empleado_id=empleado_id, fecha=fecha, tipo__in=AJUSTES_FALTA
        )
        .select_related("autor")
        .order_by("-creada_en", "-id")
        .first()
    )
    return ultimo


def version(ultimo: MovimientoEmpleado | None) -> str:
    """Lo que vio el administrador: el último ajuste del día ("" si no hay ninguno).
    Con el tipo no basta: marcada, deshecha y marcada otra vez se verían igual."""
    return "" if ultimo is None else str(ultimo.pk)


def es_futuro(e: Empleado, fecha: date, ahora: datetime) -> bool:
    """El día todavía no empieza en el puesto que tenía ese día."""
    return fecha > fecha_local(ahora, zona_en(e, fecha))


def por_que_no(
    dia: DiaEmpleado, accion: AccionFalta, futuro: bool, vigente: AjusteFalta | None
) -> str:
    """Por qué el día no admite ``accion``, en palabras."""
    if vigente is not None and accion is not AccionFalta.DESHACER:
        texto = "falta marcada" if vigente is AjusteFalta.MARCADA else "falta quitada"
        return f"Ese día ya tiene un ajuste ({texto}). Si quieres cambiarlo, primero deshazlo."
    r = dia.resultado
    if dia.error is not None or r is None:
        return f"Ese día no se pudo calcular ({dia.error}). Resuélvelo antes."
    if futuro:
        return "Ese día todavía no empieza en su puesto."
    if r.situacion is SituacionDia.NO_APLICA:
        return "Ese día está fuera de su periodo de trabajo (antes del ingreso o tras la baja)."
    if r.vacaciones:
        return "Ese día está de vacaciones: no cuenta como falta."
    if not r.dia_laboral:
        return "Ese día es de descanso: no cuenta como falta."
    if accion is AccionFalta.MARCAR:
        return "El sistema ya cuenta ese día como falta."
    if accion is AccionFalta.QUITAR and Incidencia.FALTA not in r.incidencias:
        if r.situacion is SituacionDia.EN_CURSO:
            return "Ese día todavía no termina: aún no es falta."
        return "Ese día no es falta: registró su entrada."
    return "Ese día no tiene una falta marcada ni quitada."


@sensitive_variables()
@transaction.atomic
def ajustar_falta(
    empleado_id: int,
    fecha: date,
    accion: AccionFalta,
    antes: str,
    texto_motivo: str,
    autor: User,
    ahora: datetime,
    ip: str | None = None,
) -> MovimientoEmpleado:
    """Guarda la decisión si el día sigue como el administrador lo vio (``antes``:
    la ``version`` del día que se le mostró)."""
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        raise FaltaInvalida(str(ex), "motivo") from None
    # El mismo candado que las correcciones y la baja: nadie cambia el día en medio.
    e = empleado_con_candado(empleado_id, bloquear=True)
    ultimo = ultimo_ajuste(e.pk, fecha)
    if version(ultimo) != antes:
        if (
            ultimo is not None
            and ultimo.tipo == _TIPO[accion]
            and ultimo.autor_id == autor.pk
            and ultimo.creada_en >= ahora - _VENTANA_DOBLE_ENVIO
        ):
            raise FaltaYaGuardada("Eso ya estaba guardado.")
        raise FaltaInvalida(CAMBIO_EN_MEDIO)
    vigente = ajuste_vigente(e.pk, fecha)
    [dia] = evaluar_periodo([e], fecha, fecha, ahora)[e.pk]
    futuro = es_futuro(e, fecha, ahora)
    if accion not in acciones_falta(dia.resultado, vigente, futuro):
        raise FaltaInvalida(por_que_no(dia, accion, futuro, vigente))
    m = MovimientoEmpleado.objects.create(
        empleado=e, tipo=_TIPO[accion], fecha=fecha, motivo=motivo, autor=autor
    )
    Bitacora.objects.create(
        actor=autor,
        accion=_BITACORA[accion],
        objeto_tipo="Empleado",
        objeto_id=str(e.pk),
        detalle={"fecha": fecha.isoformat()},
        ip=ip,
    )
    return m
