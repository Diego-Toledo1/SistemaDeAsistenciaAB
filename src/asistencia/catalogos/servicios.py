"""Catálogos desde el panel (parte 7a, D-105): crear, cambiar nombre, desactivar.

Nada se borra: un renglón del catálogo puede tener checadas, celulares o
personas. Desactivar solo lo quita de las opciones para lo nuevo; en un puesto,
además, su celular deja de checar (como ya hacía el sistema). Todo cambio va a
la bitácora con quién, qué y cuándo (D-058).

Criterios de Claude dentro del plan aprobado (reversibles):
- El nombre lleva al menos una letra; no puede repetirse entre hermanos, sin
  distinguir mayúsculas ni acentos.
- No se cambia de lugar (un servicio no se pasa a otra ciudad).
- La zona horaria de un puesto solo cambia mientras no tenga registros.
- Un nivel no se desactiva con hijos activos, ni se reactiva con su padre inactivo.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, models, transaction
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.comun.texto import limpiar

# Un doble envío llega en segundos; el mismo nombre más tarde ya es un error.
_VENTANA_DOBLE_ENVIO = timedelta(minutes=2)
# Candado de transacción para crear y renombrar (uno para todo el catálogo:
# los cambios son pocos y así dos administradores no crean el mismo nombre).
_CANDADO = 7_100_001


@dataclass(frozen=True, slots=True)
class Nivel:
    clave: str
    modelo: type[Any]  # Empresa, Zona, Ciudad, Servicio o Puesto
    padre: str | None  # nombre del campo del padre
    campo_activo: str
    singular: str  # "el puesto"
    plural: str  # "puestos"
    femenino: bool


NIVELES: dict[str, Nivel] = {
    "empresa": Nivel("empresa", Empresa, None, "activa", "la empresa", "empresas", True),
    "zona": Nivel("zona", Zona, None, "activa", "la zona", "zonas", True),
    "ciudad": Nivel("ciudad", Ciudad, "zona", "activa", "la ciudad", "ciudades", True),
    "servicio": Nivel("servicio", Servicio, "ciudad", "activo", "el servicio", "servicios", False),
    "puesto": Nivel("puesto", Puesto, "servicio", "activo", "el puesto", "puestos", False),
}
HIJO = {"zona": "ciudad", "ciudad": "servicio", "servicio": "puesto"}
ZONAS = dict(ZONAS_HORARIAS_MX)


class CatalogoInvalido(Exception):
    """No se guardó nada; el mensaje se puede mostrar al administrador."""


class ZonaInvalida(CatalogoInvalido):
    """El error es de la zona horaria del puesto, no del nombre."""


class YaGuardado(Exception):
    """Doble envío: lo mismo ya se había guardado (``obj``)."""

    def __init__(self, obj: Any) -> None:
        super().__init__()
        self.obj = obj


def nombre_maximo(nivel: Nivel) -> int:
    campo = nivel.modelo._meta.get_field("nombre")
    return int(campo.max_length or 0)


def revisar_nombre(nivel: Nivel, texto: str) -> str:
    nombre = limpiar(texto)
    if not nombre:
        raise CatalogoInvalido("Escribe el nombre.")
    if not any(unicodedata.category(c).startswith("L") for c in nombre):
        raise CatalogoInvalido("El nombre necesita al menos una letra.")
    maximo = nombre_maximo(nivel)
    if len(nombre) > maximo:
        raise CatalogoInvalido(f"El nombre debe tener a lo más {maximo} caracteres.")
    return nombre


def clave_nombre(nombre: str) -> str:
    """Para comparar: sin mayúsculas ni acentos ("Médico" = "medico")."""
    sin_acentos = unicodedata.normalize("NFKD", nombre.casefold())
    return "".join(c for c in sin_acentos if not unicodedata.combining(c))


def revisar_zona(zona: str) -> str:
    if zona not in ZONAS:
        raise ZonaInvalida("Elige la zona horaria del puesto.")
    return zona


def activo(obj: models.Model, nivel: Nivel) -> bool:
    return bool(getattr(obj, nivel.campo_activo))


def _hermanos(nivel: Nivel, padre_id: int | None) -> models.QuerySet[Any]:
    qs: models.QuerySet[Any] = nivel.modelo.objects.all()
    if nivel.padre is not None:
        qs = qs.filter(**{f"{nivel.padre}_id": padre_id})
    return qs


def _repetido(nivel: Nivel, padre_id: int | None, nombre: str, excepto: int | None = None) -> Any:
    clave = clave_nombre(nombre)
    for otro in _hermanos(nivel, padre_id).exclude(pk=excepto).only("pk", "nombre"):
        if clave_nombre(otro.nombre) == clave:
            return otro
    return None


def _candado() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_CANDADO])


def _detalle(nivel: Nivel, obj: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"nivel": nivel.clave, "nombre": obj.nombre}
    if nivel.padre is not None:
        d["padre"] = getattr(obj, f"{nivel.padre}_id")
    if nivel.clave == "puesto":
        d["zona_horaria"] = obj.zona_horaria
    return d


def _bitacora(accion: str, obj: Any, detalle: dict[str, Any], actor: User, ip: str | None) -> None:
    Bitacora.objects.create(
        actor=actor,
        accion=accion,
        objeto_tipo=type(obj).__name__,
        objeto_id=str(obj.pk),
        detalle=detalle,
        ip=ip,
    )


def tiene_registros(puesto: Puesto) -> bool:
    """Con personas asignadas, checadas, registros manuales o dudas, su zona horaria
    ya no cambia: los días de esas personas se calculan con ella, aunque checaran
    desde el celular de otro puesto."""
    from asistencia.personal.models import AsignacionPuesto, Empleado
    from asistencia.registros.models import Checada, Correccion, MensajeDuda

    return (
        Empleado.objects.filter(puesto=puesto).exists()
        # Quien estuvo antes en el puesto (D-106) también tiene días en su zona.
        or AsignacionPuesto.objects.filter(puesto=puesto).exists()
        or Checada.objects.filter(puesto=puesto).exists()
        or Correccion.objects.filter(puesto=puesto).exists()
        or MensajeDuda.objects.filter(puesto=puesto).exists()
    )


@transaction.atomic
def crear(
    nivel: Nivel,
    padre_id: int | None,
    texto: str,
    zona_horaria: str,
    actor: User,
    ip: str | None = None,
) -> Any:
    nombre = revisar_nombre(nivel, texto)
    datos: dict[str, Any] = {"nombre": nombre}
    if nivel.clave == "puesto":
        datos["zona_horaria"] = revisar_zona(zona_horaria)
    _candado()
    if nivel.padre is not None:
        padre_nivel = NIVELES[nivel.padre]
        padre = padre_nivel.modelo.objects.filter(pk=padre_id).first()
        if padre is None:
            raise CatalogoInvalido("Ese lugar ya no existe.")
        if not activo(padre, padre_nivel):
            raise CatalogoInvalido(f"No se agregan {nivel.plural} a un lugar inactivo.")
        datos[nivel.padre] = padre
    otro = _repetido(nivel, padre_id, nombre)
    if otro is not None:
        reciente = Bitacora.objects.filter(
            accion="CATALOGO_CREADO",
            objeto_tipo=nivel.modelo.__name__,
            objeto_id=str(otro.pk),
            actor=actor,
            creada_en__gte=timezone.now() - _VENTANA_DOBLE_ENVIO,
        ).exists()
        if reciente and otro.nombre == nombre and activo(otro, nivel):
            raise YaGuardado(otro)
        inactivo = "" if activo(otro, nivel) else " (está inactivo; puedes reactivarlo)"
        raise CatalogoInvalido(f"Ya existe con ese nombre: {otro.nombre}{inactivo}.")
    try:
        with transaction.atomic():
            obj = nivel.modelo.objects.create(**datos)
    except IntegrityError:  # otra vía sin el candado; no debería pasar
        raise CatalogoInvalido("Ya existe con ese nombre.") from None
    _bitacora("CATALOGO_CREADO", obj, _detalle(nivel, obj), actor, ip)
    return obj


@transaction.atomic
def cambiar(
    nivel: Nivel,
    pk: int,
    texto: str,
    zona_horaria: str,
    actor: User,
    ip: str | None = None,
) -> bool:
    """Cambia el nombre (y en un puesto sin registros, la zona horaria).

    ``False`` si no había nada que cambiar (por ejemplo, un doble envío)."""
    nombre = revisar_nombre(nivel, texto)
    _candado()
    obj = nivel.modelo.objects.select_for_update().filter(pk=pk).first()
    if obj is None:
        raise CatalogoInvalido("Ya no existe.")
    antes = _detalle(nivel, obj)
    campos = []
    if nivel.clave == "puesto" and zona_horaria != obj.zona_horaria:
        revisar_zona(zona_horaria)
        if tiene_registros(obj):
            raise ZonaInvalida(
                "Este puesto ya tiene personas o registros: su zona horaria no se cambia."
                " Si de verdad es otra, crea un puesto nuevo."
            )
        obj.zona_horaria = zona_horaria
        campos.append("zona_horaria")
    if nombre != obj.nombre:
        padre_id = getattr(obj, f"{nivel.padre}_id") if nivel.padre else None
        otro = _repetido(nivel, padre_id, nombre, excepto=obj.pk)
        if otro is not None:
            raise CatalogoInvalido(f"Ya existe con ese nombre: {otro.nombre}.")
        obj.nombre = nombre
        campos.append("nombre")
    if not campos:
        return False
    try:
        with transaction.atomic():
            obj.save(update_fields=campos)
    except IntegrityError:
        raise CatalogoInvalido("Ya existe con ese nombre.") from None
    _bitacora(
        "CATALOGO_CAMBIADO", obj, {"antes": antes, "despues": _detalle(nivel, obj)}, actor, ip
    )
    return True


@dataclass(frozen=True, slots=True)
class Impacto:
    """Lo que pasa al desactivar; se muestra antes de confirmar."""

    hijos_activos: int = 0
    personas: int = 0
    celulares: int = 0
    padre_inactivo: str = ""
    padre_femenino: bool = False


def _personas_activas(**filtro: Any) -> int:
    from asistencia.personal.models import Empleado

    hoy = timezone.localdate()
    return int(
        Empleado.objects.filter(**filtro)
        .filter(models.Q(fecha_baja__isnull=True) | models.Q(fecha_baja__gte=hoy))
        .count()
    )


def impacto(nivel: Nivel, obj: Any) -> Impacto:
    from asistencia.dispositivos.models import Dispositivo

    hijos = 0
    if nivel.clave in HIJO:
        hijo = NIVELES[HIJO[nivel.clave]]
        hijos = hijo.modelo.objects.filter(
            **{f"{hijo.padre}_id": obj.pk, hijo.campo_activo: True}
        ).count()
    padre_inactivo, padre_femenino = "", False
    if nivel.padre is not None:
        padre = getattr(obj, nivel.padre)
        if not activo(padre, NIVELES[nivel.padre]):
            padre_inactivo = padre.nombre
            padre_femenino = NIVELES[nivel.padre].femenino
    if nivel.clave == "empresa":
        return Impacto(personas=_personas_activas(empresa=obj))
    if nivel.clave == "puesto":
        return Impacto(
            personas=_personas_activas(puesto=obj),
            celulares=Dispositivo.objects.filter(puesto=obj, revocado_en__isnull=True).count(),
            padre_inactivo=padre_inactivo,
            padre_femenino=padre_femenino,
        )
    return Impacto(
        hijos_activos=hijos, padre_inactivo=padre_inactivo, padre_femenino=padre_femenino
    )


def bloqueo(nivel: Nivel, i: Impacto, quiere_activo: bool) -> str:
    """Por qué no se puede; vacío si sí se puede."""
    if not quiere_activo and i.hijos_activos:
        hijo = NIVELES[HIJO[nivel.clave]]
        if i.hijos_activos == 1:
            ese = "esa" if hijo.femenino else "ese"
            activo_ = "activa" if hijo.femenino else "activo"
            return f"Tiene 1 {hijo.clave} {activo_}: primero desactiva {ese} {hijo.clave}."
        activos = "activas" if hijo.femenino else "activos"
        cada = "cada una" if hijo.femenino else "cada uno"
        return f"Tiene {i.hijos_activos} {hijo.plural} {activos}: primero desactiva {cada}."
    if quiere_activo and i.padre_inactivo:
        inactivo = "inactiva" if i.padre_femenino else "inactivo"
        return (
            f"Está dentro de {i.padre_inactivo}, que está {inactivo}: primero reactiva ese lugar."
        )
    return ""


@transaction.atomic
def cambiar_estado(
    nivel: Nivel, pk: int, quiere_activo: bool, actor: User, ip: str | None = None
) -> bool:
    """Desactiva o reactiva. ``False`` si ya estaba así (doble envío)."""
    _candado()
    obj = nivel.modelo.objects.select_for_update().filter(pk=pk).first()
    if obj is None:
        raise CatalogoInvalido("Ya no existe.")
    if activo(obj, nivel) == quiere_activo:
        return False
    motivo = bloqueo(nivel, impacto(nivel, obj), quiere_activo)
    if motivo:
        raise CatalogoInvalido(motivo)
    setattr(obj, nivel.campo_activo, quiere_activo)
    obj.save(update_fields=[nivel.campo_activo])
    accion = "CATALOGO_REACTIVADO" if quiere_activo else "CATALOGO_DESACTIVADO"
    _bitacora(accion, obj, {"nivel": nivel.clave}, actor, ip)
    return True
