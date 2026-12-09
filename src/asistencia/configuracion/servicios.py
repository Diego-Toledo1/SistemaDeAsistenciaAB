"""Reglas desde el panel (D-108, D-130): una versión nueva desde hoy o después.

Las versiones no se editan ni se borran. Una equivocada se corrige guardando otra
con la misma fecha desde: vale la última creada. Antes de guardar se comprueba
que la versión que vio el administrador al confirmar siga siendo la que vale.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import ZONAS_HORARIAS_MX
from asistencia.configuracion.models import ORDEN_REGLAS, ConfiguracionReglas
from asistencia.dominio.reglas import (
    MAX_DUDAS_POR_DIA,
    MAX_DURACION_COMIDA_MIN,
    MAX_ENTRE_CHECADAS_MIN,
    MAX_TOLERANCIA_MIN,
    ReglaComida,
    ReglasAsistencia,
    ReglasInvalidas,
)
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.empleados import DatosInvalidos, revisar_motivo

_CANDADO: Final = 7_100_004
_VENTANA_DOBLE_ENVIO: Final = timedelta(minutes=2)
DIAS_ADELANTE: Final = 366
MAX_FESTIVOS: Final = 60

DIAS: Final = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
CAMBIO_EN_MEDIO: Final = (
    "Las reglas cambiaron mientras revisabas (otro administrador guardó una versión)."
    " Revisa otra vez."
)


class ReglasYaGuardadas(Exception):
    """Doble envío: el mismo administrador acaba de guardar exactamente esta versión."""


@dataclass(frozen=True, slots=True)
class DatosReglas:
    vigente_desde: date
    tolerancia_entrada_min: int
    dias_laborales: tuple[int, ...]
    duracion_comida_min: int
    tolerancia_comida_min: int
    minutos_entre_checadas: int
    dudas_por_dia: int
    festivos: tuple[date, ...]


@dataclass(frozen=True, slots=True)
class Cambio:
    nombre: str
    antes: str
    despues: str


def hoy_mas_adelantado() -> date:
    """El "hoy" más avanzado entre las zonas de México: desde ese día, una versión
    nueva no cambia un día que ya pasó en ninguna zona (D-108)."""
    ahora = timezone.now()
    return max(fecha_local(ahora, ZoneInfo(z)) for z, _ in ZONAS_HORARIAS_MX)


def vigente_en(fecha: date) -> ConfiguracionReglas | None:
    """La versión que vale ese día: la de fecha más reciente y, en la misma fecha,
    la creada al último."""
    version: ConfiguracionReglas | None = (
        ConfiguracionReglas.objects.filter(vigente_desde__lte=fecha)
        .order_by(*(f"-{c}" for c in ORDEN_REGLAS))
        .first()
    )
    return version


def version(v: ConfiguracionReglas | None) -> str:
    return "" if v is None else str(v.pk)


def siguiente_fecha(fecha: date) -> date | None:
    """La primera fecha posterior con otra versión: hasta ahí vale una de ``fecha``."""
    return (
        ConfiguracionReglas.objects.filter(vigente_desde__gt=fecha)
        .order_by("vigente_desde")
        .values_list("vigente_desde", flat=True)
        .first()
    )


def huella(fecha: date) -> str:
    """Lo que vio el administrador al confirmar: la versión que vale ese día y la
    última creada con fecha posterior. Si otro guarda reglas que valen ese día o
    después, la huella cambia y se pide revisar otra vez."""
    posterior = (
        ConfiguracionReglas.objects.filter(vigente_desde__gt=fecha).order_by("-creada_en").first()
    )
    return f"{version(vigente_en(fecha))}|{version(posterior)}"


def de_version(v: ConfiguracionReglas, desde: date) -> DatosReglas:
    """Los valores de una versión, como punto de partida de una nueva."""
    return DatosReglas(
        vigente_desde=desde,
        tolerancia_entrada_min=v.tolerancia_entrada_min,
        dias_laborales=tuple(sorted(v.dias_laborales)),
        duracion_comida_min=v.duracion_comida_min,
        tolerancia_comida_min=v.tolerancia_comida_min,
        minutos_entre_checadas=v.minutos_entre_checadas,
        dudas_por_dia=v.dudas_por_dia,
        festivos=tuple(sorted(v.festivos)),
    )


def _minutos(n: int) -> str:
    return f"{n} minuto{'' if n == 1 else 's'}"


def _dias(dias: tuple[int, ...]) -> str:
    return ", ".join(DIAS[d] for d in sorted(dias))


def _festivos(f: tuple[date, ...]) -> str:
    return ", ".join(f"{d:%d/%m/%Y}" for d in sorted(f)) or "Ninguno"


def textos(d: DatosReglas) -> list[tuple[str, str]]:
    """Cada regla con su valor, para mostrarla."""
    return [
        ("Tolerancia de entrada", _minutos(d.tolerancia_entrada_min)),
        ("Días laborales", _dias(d.dias_laborales)),
        ("Duración de la comida", _minutos(d.duracion_comida_min)),
        (
            "Tolerancia de la comida",
            _minutos(d.tolerancia_comida_min) if d.tolerancia_comida_min else "Sin tolerancia",
        ),
        ("Tiempo mínimo entre checadas", _minutos(d.minutos_entre_checadas)),
        (
            "Dudas por persona al día",
            str(d.dudas_por_dia) if d.dudas_por_dia else "Ninguna (sin botón)",
        ),
        ("Días festivos (descanso)", _festivos(d.festivos)),
    ]


def cambios(antes: DatosReglas | None, despues: DatosReglas) -> list[Cambio]:
    nuevos = textos(despues)
    if antes is None:
        return [Cambio(n, "Sin reglas", v) for n, v in nuevos]
    return [Cambio(n, a, v) for (n, a), (_, v) in zip(textos(antes), nuevos, strict=True) if a != v]


def _sin_fecha(d: DatosReglas) -> DatosReglas:
    return DatosReglas(date.min, *(getattr(d, c) for c in DatosReglas.__slots__[1:]))


def revisar(d: DatosReglas) -> DatosReglas:
    """Rangos y fecha; todos los errores a la vez, cada uno con su campo."""
    errores: dict[str, str] = {}
    minimo = hoy_mas_adelantado()
    if not (minimo <= d.vigente_desde <= minimo + timedelta(days=DIAS_ADELANTE)):
        errores["vigente_desde"] = (
            f"Debe ser desde el {minimo:%d/%m/%Y} (hoy en la zona más adelantada de México)"
            " y a lo más un año adelante: una versión nueva no cambia días pasados."
        )
    if not 0 <= d.tolerancia_entrada_min <= MAX_TOLERANCIA_MIN:
        errores["tolerancia_entrada_min"] = f"Debe ser de 0 a {MAX_TOLERANCIA_MIN} minutos."
    dias = tuple(sorted(set(d.dias_laborales)))
    if not dias:
        errores["dias_laborales"] = "Elige al menos un día laboral."
    elif not set(dias) <= set(range(7)):
        errores["dias_laborales"] = "Elige días de la lista."
    if not 1 <= d.duracion_comida_min <= MAX_DURACION_COMIDA_MIN:
        errores["duracion_comida_min"] = f"Debe ser de 1 a {MAX_DURACION_COMIDA_MIN} minutos."
    elif not 0 <= d.tolerancia_comida_min < d.duracion_comida_min:
        errores["tolerancia_comida_min"] = "Debe ser de 0 a menos que la duración de la comida."
    if not 0 <= d.minutos_entre_checadas <= MAX_ENTRE_CHECADAS_MIN:
        errores["minutos_entre_checadas"] = f"Debe ser de 0 a {MAX_ENTRE_CHECADAS_MIN} minutos."
    if not 0 <= d.dudas_por_dia <= MAX_DUDAS_POR_DIA:
        errores["dudas_por_dia"] = f"Debe ser de 0 a {MAX_DUDAS_POR_DIA}."
    festivos = tuple(sorted(set(d.festivos)))
    if len(festivos) > MAX_FESTIVOS:
        errores["festivos"] = f"A lo más {MAX_FESTIVOS} días festivos."
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    limpio = DatosReglas(
        d.vigente_desde,
        d.tolerancia_entrada_min,
        dias,
        d.duracion_comida_min,
        d.tolerancia_comida_min,
        d.minutos_entre_checadas,
        d.dudas_por_dia,
        festivos,
    )
    try:
        _a_dominio(limpio)
    except ReglasInvalidas as ex:  # no debería pasar: se revisó arriba
        raise DatosInvalidos(str(ex)) from None
    return limpio


def _a_dominio(d: DatosReglas) -> ReglasAsistencia:
    return ReglasAsistencia(
        tolerancia_entrada_min=d.tolerancia_entrada_min,
        dias_laborales=frozenset(d.dias_laborales),
        regla_comida=ReglaComida.REGISTRO_E_INCIDENCIA,
        duracion_comida_min=d.duracion_comida_min,
        tolerancia_comida_min=d.tolerancia_comida_min,
        minutos_entre_checadas=d.minutos_entre_checadas,
        dudas_por_dia=d.dudas_por_dia,
        festivos=frozenset(d.festivos),
    )


@dataclass(frozen=True, slots=True)
class Resumen:
    datos: DatosReglas
    base: ConfiguracionReglas | None
    cambios: list[Cambio]
    hasta: date | None  # último día en que vale: el anterior a la siguiente versión
    huella: str


def resumen(d: DatosReglas) -> Resumen:
    """Lo que se va a guardar, la versión que vale ese día, qué cambia y hasta cuándo."""
    limpio = revisar(d)
    base = vigente_en(limpio.vigente_desde)
    antes = de_version(base, limpio.vigente_desde) if base else None
    lista = cambios(antes, limpio)
    if not lista:
        raise DatosInvalidos(
            f"Así ya son las reglas el {limpio.vigente_desde:%d/%m/%Y}: no cambia nada.",
            "tolerancia_entrada_min",
        )
    siguiente = siguiente_fecha(limpio.vigente_desde)
    hasta = siguiente - timedelta(days=1) if siguiente else None
    return Resumen(limpio, base, lista, hasta, huella(limpio.vigente_desde))


@transaction.atomic
def guardar(
    d: DatosReglas,
    antes: str,
    texto_motivo: str,
    actor: User,
    ip: str | None = None,
) -> ConfiguracionReglas:
    """``antes``: la ``huella`` de cuando el administrador confirmó."""
    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    try:
        limpio = revisar(d)
    except DatosInvalidos as ex:
        raise DatosInvalidos(str(ex), ex.campo, {**ex.errores, **errores}) from None
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_CANDADO])
    base = vigente_en(limpio.vigente_desde)
    if huella(limpio.vigente_desde) != antes:
        # El mismo administrador acaba de guardar exactamente esto: doble envío.
        if (
            base is not None
            and base.autor_id == actor.pk
            and base.vigente_desde == limpio.vigente_desde
            and base.creada_en >= timezone.now() - _VENTANA_DOBLE_ENVIO
            and _sin_fecha(de_version(base, limpio.vigente_desde)) == _sin_fecha(limpio)
        ):
            raise ReglasYaGuardadas
        raise DatosInvalidos(CAMBIO_EN_MEDIO)
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    anterior = de_version(base, limpio.vigente_desde) if base else None
    lista = cambios(anterior, limpio)
    if not lista:
        raise DatosInvalidos(
            f"Así ya son las reglas el {limpio.vigente_desde:%d/%m/%Y}: no cambia nada."
        )
    # Creada después de todas: "vale la última" no depende de que el reloj avance.
    ultima = (
        ConfiguracionReglas.objects.order_by("-creada_en")
        .values_list("creada_en", flat=True)
        .first()
    )
    creada = timezone.now()
    if ultima is not None and creada <= ultima:
        creada = ultima + timedelta(microseconds=1)
    nueva = ConfiguracionReglas.objects.create(
        vigente_desde=limpio.vigente_desde,
        tolerancia_entrada_min=limpio.tolerancia_entrada_min,
        dias_laborales=list(limpio.dias_laborales),
        regla_comida=ReglaComida.REGISTRO_E_INCIDENCIA.value,
        duracion_comida_min=limpio.duracion_comida_min,
        tolerancia_comida_min=limpio.tolerancia_comida_min,
        minutos_entre_checadas=limpio.minutos_entre_checadas,
        dudas_por_dia=limpio.dudas_por_dia,
        festivos=list(limpio.festivos),
        motivo=motivo,
        autor=actor,
        creada_en=creada,
    )
    Bitacora.objects.create(
        actor=actor,
        accion="REGLAS_NUEVA_VERSION",
        objeto_tipo="ConfiguracionReglas",
        objeto_id=str(nueva.pk),
        detalle={
            "desde": limpio.vigente_desde.isoformat(),
            "reemplaza": version(base)
            if base and base.vigente_desde == limpio.vigente_desde
            else "",
            "cambios": [c.nombre for c in lista],
        },
        ip=ip,
    )
    return nueva
