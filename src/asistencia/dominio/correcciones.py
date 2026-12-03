"""Hora vigente de cada checada después de las correcciones.

El registro original nunca cambia: las correcciones se guardan aparte y aquí
se aplican, en el orden en que se hicieron, para obtener lo que vale hoy.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from asistencia.dominio.evaluacion import Checada
from asistencia.dominio.jornada import SECUENCIA, TipoChecada
from asistencia.dominio.tiempo import fecha_local


class AccionCorreccion(StrEnum):
    AJUSTAR_HORA = "AJUSTAR_HORA"
    AGREGAR = "AGREGAR"
    ANULAR = "ANULAR"


@dataclass(frozen=True, slots=True)
class ChecadaOriginal:
    id: str
    tipo: TipoChecada
    instante: datetime
    zona: ZoneInfo
    fuera_de_puesto: bool = False


@dataclass(frozen=True, slots=True)
class CorreccionDato:
    accion: AccionCorreccion
    creada_en: datetime
    # Al ajustar o anular: la checada original o el registro manual que se corrige.
    checada_id: str | None = None
    tipo: TipoChecada | None = None
    instante: datetime | None = None
    # Registro manual (AGREGAR): su id, para poder corregirlo, y su zona y si fue
    # fuera de su puesto (parte 5b).
    id: str | None = None
    zona: ZoneInfo | None = None
    fuera_de_puesto: bool = False


def aplicar_correcciones(
    originales: Iterable[ChecadaOriginal],
    correcciones: Iterable[CorreccionDato],
    zona_agregadas: ZoneInfo,
) -> dict[date, list[Checada]]:
    """Checadas vigentes de un empleado, agrupadas por su día local.

    Las correcciones se aplican en el orden en que se hicieron:

    - Ajustar cambia la hora de una checada.
    - Anular la quita; una checada anulada ya no se ajusta.
    - Agregar pone una checada en la zona del registro manual (o, si no la
      trae, en la del puesto del empleado). Un registro manual se ajusta o se
      anula igual que una original, con su id.
    - Si en un día quedan varias del mismo tipo y alguna es agregada, vale la
      más reciente en una sola escala de tiempo: una original cuenta desde que
      se registró o desde su último ajuste; una agregada, desde que se agregó.
      La que queda lleva ``sustituyo_otra`` para que el día salga marcado: no
      se oculta nada en silencio (D-088).
    - Si todas son originales (p. ej. un ajuste movió una checada a un día que
      ya tenía una de ese tipo), se dejan todas: el cálculo lo reporta como
      error para que un administrador lo resuelva.
    - Una corrección que apunta a una checada que no se pasó se ignora.
    """
    # clave -> (checada vigente, momento de su último cambio, ¿es agregada?)
    vigentes: dict[str, tuple[Checada, datetime, bool]] = {
        o.id: (Checada(o.tipo, o.instante, o.fuera_de_puesto, o.zona), o.instante, False)
        for o in originales
    }
    for n, c in enumerate(sorted(correcciones, key=lambda c: c.creada_en)):
        if c.accion is AccionCorreccion.ANULAR and c.checada_id in vigentes:
            del vigentes[c.checada_id]
        elif c.accion is AccionCorreccion.AJUSTAR_HORA and c.checada_id in vigentes:
            if c.instante is not None:
                previa, _, agregada = vigentes[c.checada_id]
                ajustada = replace(previa, instante=c.instante, corregida=True)
                vigentes[c.checada_id] = (ajustada, c.creada_en, agregada)
        elif c.accion is AccionCorreccion.AGREGAR and c.tipo is not None and c.instante:
            nueva = Checada(
                c.tipo,
                c.instante,
                c.fuera_de_puesto,
                zona=c.zona or zona_agregadas,
                corregida=True,
            )
            vigentes[c.id or f"agregada-{n}"] = (nueva, c.creada_en, True)
    grupos: dict[tuple[date, TipoChecada], list[tuple[Checada, datetime, bool]]] = {}
    for item in vigentes.values():
        grupos.setdefault((_dia(item[0], zona_agregadas), item[0].tipo), []).append(item)
    por_dia: dict[date, list[Checada]] = {}
    for (dia, _), items in grupos.items():
        checadas = [checada for checada, _, _ in items]
        if len(items) > 1 and any(agregada for _, _, agregada in items):
            ganadora = max(items, key=lambda i: i[1])[0]
            checadas = [replace(ganadora, sustituyo_otra=True)]
        por_dia.setdefault(dia, []).extend(checadas)
    return por_dia


def _dia(c: Checada, zona: ZoneInfo) -> date:
    return fecha_local(c.instante, c.zona or zona)


# Validación de una corrección desde el panel (parte 5a). Mensajes para el
# administrador; ``None`` = se puede guardar.

ORDEN_INCORRECTO = "No respeta el orden de las otras checadas del día."
HORA_FUTURA = "Esa hora todavía no llega."
HAY_POSTERIORES = "Hay checadas posteriores ese día; anúlalas o corrígelas primero."


def _inversiones(horas: dict[TipoChecada, list[datetime]]) -> int:
    """Pares de checadas del día que están fuera del orden de la jornada."""
    lista = [h for tipo in SECUENCIA for h in sorted(horas.get(tipo, []))]
    return sum(1 for i, a in enumerate(lista) for b in lista[i + 1 :] if b <= a)


def validar_ajuste(
    vigentes: Iterable[Checada], tipo: TipoChecada, nueva: datetime, ahora: datetime
) -> str | None:
    """La hora nueva de la checada ``tipo`` no puede ser futura ni desordenar el día.

    Si el día ya estaba desordenado (p. ej. un reloj atrasado), se acepta un ajuste
    que lo deja menos desordenado: así se arregla paso a paso (D-088).
    """
    if nueva > ahora:
        return HORA_FUTURA
    antes: dict[TipoChecada, list[datetime]] = {}
    for c in vigentes:
        antes.setdefault(c.tipo, []).append(c.instante)
    despues = {t: hs for t, hs in antes.items() if t is not tipo}
    despues[tipo] = [nueva]
    inv = _inversiones(despues)
    return None if inv == 0 or inv < _inversiones(antes) else ORDEN_INCORRECTO


YA_EXISTE = "Ya existe esa checada ese día; corrígela desde su historial."
FALTAN_PREVIAS = "Antes falta registrar: {}."
NOMBRES = {
    TipoChecada.ENTRADA: "entrada",
    TipoChecada.SALIDA_COMIDA: "salida a comer",
    TipoChecada.REGRESO_COMIDA: "regreso de comer",
    TipoChecada.SALIDA: "salida",
}


def validar_agregado(
    vigentes: Iterable[Checada], tipo: TipoChecada, instante: datetime, ahora: datetime
) -> str | None:
    """Un registro manual no repite un tipo, no salta pasos, no es futuro ni desordena."""
    if instante > ahora:
        return HORA_FUTURA
    antes: dict[TipoChecada, list[datetime]] = {}
    for c in vigentes:
        antes.setdefault(c.tipo, []).append(c.instante)
    if tipo in antes:
        return YA_EXISTE
    faltan = [t for t in SECUENCIA[: SECUENCIA.index(tipo)] if t not in antes]
    if faltan:
        return FALTAN_PREVIAS.format(", ".join(NOMBRES[t] for t in faltan))
    despues = {**antes, tipo: [instante]}
    return ORDEN_INCORRECTO if _inversiones(despues) > _inversiones(antes) else None


def validar_anulacion(vigentes: Iterable[Checada], tipo: TipoChecada) -> str | None:
    """No se anula una checada si quedan otras posteriores en la secuencia del día."""
    despues = SECUENCIA[SECUENCIA.index(tipo) + 1 :]
    return HAY_POSTERIORES if any(c.tipo in despues for c in vigentes) else None
