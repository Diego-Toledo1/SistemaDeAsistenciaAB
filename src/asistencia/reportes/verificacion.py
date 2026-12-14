"""Verificación obligatoria antes de exportar (parte 9b, P-007, especificación 7.1).

Todo lo que decide si un reporte se puede exportar se comprueba aquí, en el
servidor; el navegador solo ayuda (cuenta los segundos y avisa que llegó al
final). Criterios del usuario (D-139):

- Las anomalías se marcan como revisadas **por persona**: una marca cubre las
  anomalías que esa persona tenía cuando se marcó.
- Una anomalía ya revisada en Incidencias (con comentario) cuenta como revisada.
- Si el contenido cambia a media verificación, las marcas que siguen valiendo se
  conservan, y los 60 segundos y el recorrido hasta el final empiezan de nuevo.

Criterios de Claude (se pueden cambiar):

- Una marca vale por anomalía (día y tipo, p. ej. "2026-12-02:RETARDO"): si una
  corrección cambia la hora pero el día sigue con la misma anomalía, la marca
  sigue valiendo.
- El servidor no puede saber si la pestaña está a la vista. Si la página se
  vuelve a abrir después de ``INACTIVIDAD`` sin ninguna acción (abrirla, marcar,
  llegar al final), el tiempo y el recorrido empiezan de nuevo: así no cuenta el
  rato que estuvo cerrada. No se reinicia en cada apertura porque sin
  JavaScript cada marca recarga la página y nunca se podría terminar.
- Marcar y llegar al final los manda el navegador del administrador: el servidor
  comprueba que sean sobre el contenido vigente, no que de verdad lo haya leído.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final

from django.conf import settings
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa
from asistencia.dominio.periodos import TipoPeriodo, periodo_de
from asistencia.registros.models import RevisionIncidencia
from asistencia.reportes import contenido as c
from asistencia.reportes.models import VerificacionReporte

# Criterio de Claude: sin actividad por más de esto, abrir la página reinicia
# el tiempo y el recorrido.
INACTIVIDAD: Final = timedelta(minutes=10)

# Lo que cuenta como "qué corrigió" mientras verificaba (bitácora de la confirmación).
CORRECCIONES: Final = frozenset(
    {
        "REGISTRO_MANUAL",
        "CHECADA_AJUSTADA",
        "CHECADA_ANULADA",
        "FALTA_MARCADA",
        "FALTA_QUITADA",
        "FALTA_DESHECHA",
        "VACACIONES_REGISTRADAS",
        "VACACIONES_CANCELADAS",
        "EMPLEADO_HORARIO",
        "EMPLEADO_PUESTO",
        "EMPLEADO_INGRESO",
        "EMPLEADO_DATOS",
        "EMPLEADO_BAJA",
        "EMPLEADO_BAJA_DESHECHA",
    }
)


class VerificacionInvalida(Exception):
    """No se pudo hacer lo pedido; el mensaje se muestra tal cual."""


class YaConfirmada(VerificacionInvalida):
    pass


YA_CONFIRMADA = "Esta verificación ya se confirmó."
CAMBIO_PERSONA = (
    "Las anomalías de esta persona cambiaron mientras revisabas. Actualiza la página para verlas"
    " y vuelve a marcarla."
)
YA_NO_APARECE = "Esta persona ya no tiene anomalías en el reporte."
INACTIVA = (
    "Volviste después de un rato sin actividad: el tiempo de lectura y el recorrido hasta el final"
    " empiezan de nuevo. Tus marcas se conservan."
)
REPORTE_CAMBIO = (
    "El reporte cambió mientras lo revisabas (se corrigió algo o cerró un día más). Las marcas"
    " que siguen valiendo se conservan; el tiempo y el recorrido hasta el final empiezan de nuevo."
)


def segundos_minimos() -> int:
    """P-007: mínimo de segundos con el reporte a la vista antes de exportar."""
    return int(settings.REPORTES_SEGUNDOS_VERIFICACION)


def reporte_de(
    v: VerificacionReporte, ahora: datetime, *, empleado_id: int | None = None
) -> c.Reporte | None:
    """El reporte de la verificación, armado otra vez con los datos de hoy.

    ``None`` si su lugar ya no existe.
    """
    alcance = c.alcance_de(c.Nivel(v.nivel), v.lugar_id)
    if alcance is None:
        return None
    periodo = periodo_de(TipoPeriodo(v.periodo), v.desde)
    return c.armar(v.empresa, alcance, periodo, ahora, empleado_id=empleado_id)


def huella_persona(persona: c.PersonaReporte) -> str:
    """Lo que el administrador vio de una persona al marcarla."""
    return c.huella_de(persona.anomalias)


def _bloquear(pk: Any, autor: User) -> VerificacionReporte:
    """La verificación del administrador, con candado; de otro, como si no existiera."""
    v = VerificacionReporte.objects.select_for_update().filter(pk=pk, autor=autor).first()
    if v is None:
        raise VerificacionReporte.DoesNotExist
    if v.confirmada_en is not None:
        raise YaConfirmada(YA_CONFIRMADA)
    return v


def iniciar(
    autor: User, empresa: Empresa, reporte: c.Reporte, ahora: datetime
) -> VerificacionReporte:
    """Empieza la verificación del reporte, o retoma la que ya estaba en curso.

    Al retomarla se conservan sus marcas; los segundos y el recorrido empiezan
    de nuevo (no cuenta el tiempo que el reporte no estuvo a la vista).
    """
    clave = {
        "autor": autor,
        "empresa": empresa,
        "nivel": reporte.alcance.nivel.value,
        "lugar_id": reporte.alcance.id,
        "periodo": reporte.periodo.tipo.value,
        "desde": reporte.periodo.desde,
    }
    for _ in range(2):  # si otra pestaña la crea a la vez, la segunda vuelta la retoma
        try:
            with transaction.atomic():
                v = (
                    VerificacionReporte.objects.select_for_update()
                    .filter(confirmada_en__isnull=True, **clave)
                    .first()
                )
                huella = reporte.huella
                if v is None:
                    return VerificacionReporte.objects.create(
                        **clave,
                        huella=huella,
                        contando_desde=ahora,
                        creada_en=ahora,
                        actividad_en=ahora,
                    )
                v.huella = huella
                v.contando_desde = ahora
                v.recorrido_en = None
                v.actividad_en = ahora
                v.save(update_fields=["huella", "contando_desde", "recorrido_en", "actividad_en"])
                return v
        except IntegrityError:
            continue
    raise VerificacionInvalida("No se pudo empezar la verificación. Intenta de nuevo.")


def abrir(pk: Any, autor: User, huella: str, ahora: datetime) -> tuple[bool, bool]:
    """Se abrió (o se actualizó) la página de la verificación.

    Guarda el contenido que se va a ver. Si cambió, o si la verificación llevaba
    más de ``INACTIVIDAD`` sin actividad, el tiempo y el recorrido empiezan de
    nuevo. Devuelve (cambió el contenido, estaba inactiva).
    """
    with transaction.atomic():
        v = _bloquear(pk, autor)
        cambio = v.huella != huella
        inactiva = ahora - v.actividad_en > INACTIVIDAD
        campos = ["huella", "actividad_en"]
        v.huella = huella
        v.actividad_en = ahora
        if cambio or inactiva:
            v.contando_desde = ahora
            v.recorrido_en = None
            campos += ["contando_desde", "recorrido_en"]
        v.save(update_fields=campos)
        return cambio, inactiva


def sincronizar(pk: Any, autor: User, huella: str, ahora: datetime) -> bool:
    """Si el contenido cambió, guarda el nuevo y reinicia tiempo y recorrido.

    Devuelve si cambió. Las marcas se quedan: valen por anomalía.
    """
    with transaction.atomic():
        v = _bloquear(pk, autor)
        if v.huella == huella:
            return False
        v.huella = huella
        v.contando_desde = ahora
        v.recorrido_en = None
        v.save(update_fields=["huella", "contando_desde", "recorrido_en"])
        return True


@dataclass(frozen=True, slots=True)
class Previa:
    """Una anomalía que ya se revisó en Incidencias."""

    autor: str
    creada_en: datetime


@dataclass(frozen=True, slots=True)
class AnomaliaEstado:
    anomalia: c.Anomalia
    previas: dict[str, Previa]  # código -> revisión en Incidencias

    @property
    def revisada_antes(self) -> bool:
        return all(x in self.previas for x in self.anomalia.codigos)


@dataclass(frozen=True, slots=True)
class PersonaEstado:
    persona: c.PersonaReporte
    anomalias: list[AnomaliaEstado]
    marcada: bool  # todas sus anomalías están revisadas (aquí o en Incidencias)
    marcada_aqui: bool  # tiene una marca de esta verificación
    huella: str

    @property
    def necesita_marca(self) -> bool:
        """Tiene anomalías que no se revisaron en Incidencias."""
        return any(not a.revisada_antes for a in self.anomalias)


@dataclass(frozen=True, slots=True)
class Estado:
    personas: list[PersonaEstado]  # solo quienes tienen anomalías
    anomalias: int
    pendientes: int  # personas por marcar
    segundos_restantes: int
    recorrido: bool

    @property
    def lista(self) -> bool:
        return not self.pendientes and not self.segundos_restantes and self.recorrido

    def faltantes(self) -> list[str]:
        """Lo que falta para poder exportar, en palabras."""
        salida = []
        if self.pendientes:
            n = self.pendientes
            salida.append(
                f"Marcar como revisada{'s' if n != 1 else ''} a {n}"
                f" persona{'s' if n != 1 else ''} con anomalías."
            )
        if self.segundos_restantes:
            salida.append(
                f"Esperar {self.segundos_restantes} segundos más con el reporte a la vista."
            )
        if not self.recorrido:
            salida.append("Bajar hasta el final del reporte.")
        return salida


def _previas(reporte: c.Reporte) -> dict[tuple[int, date, str], Previa]:
    ids = [x.empleado_id for x in reporte.personas if x.anomalias]
    if not ids or reporte.cubierto is None:
        return {}
    return {
        (r.empleado_id, r.fecha, r.incidencia): Previa(r.autor.get_username(), r.creada_en)
        for r in RevisionIncidencia.objects.filter(
            empleado_id__in=ids, fecha__range=(reporte.cubierto.desde, reporte.cubierto.hasta)
        ).select_related("autor")
    }


def estado_de(v: VerificacionReporte, reporte: c.Reporte, ahora: datetime) -> Estado:
    previas = _previas(reporte)
    marcas = v.revisadas if isinstance(v.revisadas, dict) else {}
    personas = []
    total = pendientes = 0
    for x in reporte.personas:
        if not x.anomalias:
            continue
        anomalias = [
            AnomaliaEstado(
                a,
                {
                    codigo: previa
                    for codigo in a.codigos
                    if (previa := previas.get((x.empleado_id, a.fecha, codigo))) is not None
                },
            )
            for a in x.anomalias
        ]
        hechas = marcas.get(str(x.empleado_id))
        hechas_set = set(hechas) if isinstance(hechas, list) else set()
        marcada = all(
            clave in hechas_set or codigo in ae.previas
            for ae in anomalias
            for codigo, clave in zip(ae.anomalia.codigos, ae.anomalia.claves, strict=True)
        )
        total += len(anomalias)
        pendientes += not marcada
        personas.append(PersonaEstado(x, anomalias, marcada, bool(hechas_set), huella_persona(x)))
    pasados = (ahora - v.contando_desde).total_seconds()
    restantes = max(0, segundos_minimos() - int(pasados))
    return Estado(personas, total, pendientes, restantes, v.recorrido_en is not None)


def marcar_persona(
    pk: Any, autor: User, empleado_id: int, huella_vista: str, ahora: datetime
) -> None:
    """Marca como revisadas las anomalías que la persona tiene ahora.

    Solo si son las que el administrador vio (``huella_vista``); un doble envío
    deja todo igual.
    """
    with transaction.atomic():
        v = _bloquear(pk, autor)
        reporte = reporte_de(v, ahora, empleado_id=empleado_id)
        persona = next(
            (x for x in (reporte.personas if reporte else []) if x.empleado_id == empleado_id),
            None,
        )
        if persona is None or not persona.anomalias:
            raise VerificacionInvalida(YA_NO_APARECE)
        if huella_persona(persona) != huella_vista:
            raise VerificacionInvalida(CAMBIO_PERSONA)
        marcas = dict(v.revisadas) if isinstance(v.revisadas, dict) else {}
        marcas[str(empleado_id)] = sorted(k for a in persona.anomalias for k in a.claves)
        v.revisadas = marcas
        v.actividad_en = ahora
        v.save(update_fields=["revisadas", "actividad_en"])


def marcar_recorrido(pk: Any, autor: User, huella: str, ahora: datetime) -> bool:
    """Llegó al final del reporte que tiene la huella vigente. Devuelve si quedó."""
    with transaction.atomic():
        v = _bloquear(pk, autor)
        if v.huella != huella:
            return False
        v.recorrido_en = v.recorrido_en or ahora
        v.actividad_en = ahora
        v.save(update_fields=["recorrido_en", "actividad_en"])
        return True


def _empleado_en(b: Bitacora) -> int | None:
    valor = b.objeto_id if b.objeto_tipo == "Empleado" else None
    if valor is None and isinstance(b.detalle, dict):
        valor = b.detalle.get("empleado")
    texto = str(valor) if valor is not None else ""
    return int(texto) if texto.isascii() and texto.isdigit() and len(texto) < 10 else None


def _dia(valor: Any) -> date | None:
    texto = str(valor) if valor is not None else ""
    if len(texto) != 10 or not texto.isascii():
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def _toca_el_periodo(b: Bitacora, reporte: c.Reporte) -> bool:
    """Si la entrada dice de qué días es (faltas, vacaciones), que sean del reporte.

    Las correcciones de checadas no guardan el día: cuentan si son de una persona
    del reporte.
    """
    cubierto = reporte.cubierto
    d = b.detalle if isinstance(b.detalle, dict) else {}
    if cubierto is None:
        return False
    if (fecha := _dia(d.get("fecha"))) is not None:
        return cubierto.desde <= fecha <= cubierto.hasta
    primero, ultimo = _dia(d.get("primer_dia")), _dia(d.get("ultimo_dia"))
    if primero is not None and ultimo is not None:
        return primero <= cubierto.hasta and ultimo >= cubierto.desde
    return True


def _correcciones(
    v: VerificacionReporte, reporte: c.Reporte, ahora: datetime
) -> tuple[dict[str, int], int]:
    """Lo que el administrador corrigió de este reporte mientras lo verificaba."""
    ids = {x.empleado_id for x in reporte.personas}
    cuentas: dict[str, int] = {}
    personas: set[int] = set()
    for b in Bitacora.objects.filter(
        actor=v.autor, accion__in=CORRECCIONES, creada_en__gte=v.creada_en, creada_en__lte=ahora
    ):
        e = _empleado_en(b)
        if e is None or e not in ids or not _toca_el_periodo(b, reporte):
            continue
        cuentas[b.accion] = cuentas.get(b.accion, 0) + 1
        personas.add(e)
    return dict(sorted(cuentas.items())), len(personas)


def confirmar(pk: Any, autor: User, ahora: datetime, ip: str | None = None) -> VerificacionReporte:
    """ "Sí, el formato es correcto": valida todo otra vez y deja la constancia."""
    with transaction.atomic():
        v = _bloquear(pk, autor)
        reporte = reporte_de(v, ahora)
        if reporte is None:
            raise VerificacionInvalida("El lugar de este reporte ya no existe.")
        if not reporte.personas or reporte.cubierto is None:
            raise VerificacionInvalida(
                "Este reporte ya no tiene a nadie: no hay nada que exportar."
            )
        cambio = reporte.huella != v.huella
        if cambio:
            # Se guarda (no se lanza aquí: deshacería el reinicio).
            v.huella = reporte.huella
            v.contando_desde = ahora
            v.recorrido_en = None
            v.save(update_fields=["huella", "contando_desde", "recorrido_en"])
        else:
            estado = estado_de(v, reporte, ahora)
            if not estado.lista:
                raise VerificacionInvalida("Todavía falta: " + " ".join(estado.faltantes()))
            _dejar_constancia(v, reporte, estado, autor, ahora, ip)
    if cambio:
        raise VerificacionInvalida(REPORTE_CAMBIO)
    return v


def _dejar_constancia(
    v: VerificacionReporte,
    reporte: c.Reporte,
    estado: Estado,
    autor: User,
    ahora: datetime,
    ip: str | None,
) -> None:
    cubierto = reporte.cubierto
    if cubierto is None:  # quien llama ya lo revisó
        raise VerificacionInvalida("Este reporte no tiene días cerrados.")
    correcciones, corregidas = _correcciones(v, reporte, ahora)
    v.confirmada_en = ahora
    v.save(update_fields=["confirmada_en"])
    Bitacora.objects.create(
        actor=autor,
        accion="REPORTE_VERIFICADO",
        objeto_tipo="VerificacionReporte",
        objeto_id=str(v.pk),
        detalle={
            "empresa": v.empresa_id,
            "nivel": v.nivel,
            "lugar": v.lugar_id,
            "periodo": v.periodo,
            "desde": cubierto.desde.isoformat(),
            "hasta": cubierto.hasta.isoformat(),
            "iniciada": v.creada_en.isoformat(),
            # Con el reporte a la vista, desde que se abrió o cambió por última vez.
            "segundos": int((ahora - v.contando_desde).total_seconds()),
            "segundos_minimos": segundos_minimos(),
            "personas": len(reporte.personas),
            "anomalias": estado.anomalias,
            "personas_con_anomalias": len(estado.personas),
            "personas_marcadas": sum(x.marcada_aqui for x in estado.personas),
            "correcciones": correcciones,
            "personas_corregidas": corregidas,
            "huella": v.huella,
        },
        ip=ip,
    )
