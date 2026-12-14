"""Alta y datos del personal desde el panel (parte 7b, D-105, D-111, D-114).

Cada persona checa escribiendo su nombre completo tal como se registró aquí:
por eso el nombre completo no se repite entre el personal activo (D-111). La
empresa no se cambia: un cambio de empresa es una baja y un alta nueva (D-086).

Todo va a la bitácora sin datos personales (solo qué campos cambiaron) y al
historial de la persona (``MovimientoEmpleado``), del que sale "Cambios
recientes" del Inicio (D-115).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import ZONAS_HORARIAS_MX, Empresa, Puesto
from asistencia.comun.texto import limpiar, tiene_palabra
from asistencia.dominio.identificacion import LONGITUD_MAXIMA, normalizar_nombre
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import (
    MOTIVO_MOVIMIENTO_MAXIMO,
    ORDEN_HORARIO,
    AsignacionHorario,
    AsignacionPuesto,
    Empleado,
    Genero,
    Horario,
    MovimientoEmpleado,
    TipoEmpleado,
    TipoMovimiento,
)

# Un doble envío llega en segundos; el mismo nombre más tarde ya es otra persona.
_VENTANA_DOBLE_ENVIO = timedelta(minutes=2)
# Candado de transacción para altas y cambios de nombre: dos administradores no
# pueden registrar a la vez el mismo nombre completo.
_CANDADO = 7_100_002
# Un ingreso se registra cuando ya pasó o está por pasar, no con meses de anticipación.
DIAS_ADELANTE_ALTA = 60
NACIMIENTO_MINIMO = date(1900, 1, 1)
# Los que se pueden cambiar en "Editar datos" (D-086: la empresa no).
CAMPOS_EDITABLES = ("nombre_completo", "tipo", "telefono", "fecha_nacimiento", "genero")


class DatosInvalidos(Exception):
    """No se guardó nada. ``errores`` dice qué falló en cada campo, todos a la vez
    (campo vacío: error general)."""

    def __init__(self, mensaje: str, campo: str = "", errores: dict[str, str] | None = None):
        super().__init__(mensaje)
        self.campo = campo
        self.errores = errores if errores is not None else {campo: mensaje}


class YaGuardado(Exception):
    """Doble envío: la misma alta ya se había guardado (``empleado``)."""

    def __init__(self, empleado: Empleado) -> None:
        super().__init__()
        self.empleado = empleado


@dataclass(frozen=True, slots=True)
class DatosPersona:
    nombre_completo: str
    tipo: str
    telefono: str
    fecha_nacimiento: date | None
    genero: str


@dataclass(frozen=True, slots=True)
class DatosAlta:
    persona: DatosPersona
    empresa_id: int
    puesto_id: int
    horario_id: int | None
    fecha_alta: date


def hoy() -> date:
    return timezone.localdate()


def hoy_mas_atrasado() -> date:
    """El "hoy" más temprano entre las zonas de México: alguien con baja de ayer
    en el centro puede seguir checando hoy en Tijuana."""
    ahora = timezone.now()
    return min(fecha_local(ahora, ZoneInfo(z)) for z, _ in ZONAS_HORARIAS_MX)


@sensitive_variables()
def revisar_nombre(texto: str) -> str:
    nombre = limpiar(texto)
    if not nombre:
        raise DatosInvalidos("Escribe el nombre completo.", "nombre_completo")
    if len(nombre) > LONGITUD_MAXIMA:
        raise DatosInvalidos(
            f"El nombre debe tener a lo más {LONGITUD_MAXIMA} caracteres.", "nombre_completo"
        )
    # Con lo que se compara al checar: letras sin acentos. Al menos nombre y
    # un apellido, para que de verdad sea el nombre completo (D-111).
    palabras = normalizar_nombre(nombre).split()
    # Sin números: "José L0pez" no la encontraría al escribir "José López".
    if len(palabras) < 2 or not all(p.isalpha() for p in palabras):
        raise DatosInvalidos(
            "Escribe el nombre completo con apellidos, solo con letras.", "nombre_completo"
        )
    return nombre


def _revisar_persona(d: DatosPersona, fecha_alta: date) -> DatosPersona:
    """Revisa todos los campos y reporta todos los errores juntos."""
    errores: dict[str, str] = {}
    nombre = ""
    try:
        nombre = revisar_nombre(d.nombre_completo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
    if d.tipo not in TipoEmpleado.values:
        errores["tipo"] = "Elige si es guardia o limpieza."
    if d.genero not in Genero.values:
        errores["genero"] = "Elige una opción de la lista."
    telefono = d.telefono.strip()
    if telefono and not (len(telefono) == 10 and telefono.isascii() and telefono.isdigit()):
        errores["telefono"] = "Escribe los 10 dígitos, sin espacios."
    nacimiento = d.fecha_nacimiento
    if nacimiento is not None and not (NACIMIENTO_MINIMO <= nacimiento < fecha_alta):
        errores["fecha_nacimiento"] = "La fecha de nacimiento debe ser antes del ingreso."
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    return DatosPersona(nombre, d.tipo, telefono, nacimiento, d.genero)


def errores_de_lo_escrito(nombre: str, telefono: str) -> dict[str, str]:
    """Para mostrar junto con los errores del formulario: nombre y teléfono tal
    como se escribieron (así se ven todos los errores en un solo envío)."""
    errores: dict[str, str] = {}
    try:
        revisar_nombre(nombre)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
    tel = telefono.strip()
    if tel and not (len(tel) == 10 and tel.isascii() and tel.isdigit()):
        errores["telefono"] = "Escribe los 10 dígitos, sin espacios."
    return errores


def activos_desde_hoy() -> Any:
    """Quienes siguen o seguirán trabajando: para no repetir su nombre completo."""
    dia = hoy_mas_atrasado()
    return Empleado.objects.filter(Q(fecha_baja__isnull=True) | Q(fecha_baja__gte=dia))


def nombre_repetido(nombre: str, excepto: int | None = None) -> Empleado | None:
    normalizado = normalizar_nombre(nombre)
    qs = activos_desde_hoy().filter(nombre_normalizado=normalizado)
    if excepto is not None:
        qs = qs.exclude(pk=excepto)
    repetido: Empleado | None = qs.first()
    return repetido


def _candado() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_CANDADO])


def _bitacora(
    accion: str, e: Empleado, detalle: dict[str, Any], actor: User, ip: str | None
) -> None:
    Bitacora.objects.create(
        actor=actor,
        accion=accion,
        objeto_tipo="Empleado",
        objeto_id=str(e.pk),
        detalle=detalle,
        ip=ip,
    )


@sensitive_variables()
def revisar_alta(
    persona: DatosPersona, fecha_alta: date
) -> tuple[DatosPersona | None, dict[str, str]]:
    """Datos de la persona y fecha de ingreso, como en el alta: los limpios (o
    ``None``) y todos los errores por campo. También la usa la importación."""
    errores: dict[str, str] = {}
    if not (date(2020, 1, 1) <= fecha_alta <= hoy() + timedelta(days=DIAS_ADELANTE_ALTA)):
        errores["fecha_alta"] = (
            f"La fecha de ingreso debe ser a lo más {DIAS_ADELANTE_ALTA} días adelante."
        )
    limpia = None
    try:
        limpia = _revisar_persona(persona, fecha_alta)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
    return limpia, errores


@sensitive_variables()
@transaction.atomic
def dar_de_alta(d: DatosAlta, actor: User, ip: str | None = None) -> Empleado:
    persona, errores = revisar_alta(d.persona, d.fecha_alta)
    empresa = Empresa.objects.filter(pk=d.empresa_id, activa=True).first()
    if empresa is None:
        errores["empresa"] = "Elige una empresa activa."
    puesto = Puesto.objects.filter(pk=d.puesto_id, activo=True).first()
    if puesto is None:
        errores["puesto"] = "Elige un puesto activo."
    horario = None
    # El candado de personal antes que la fila del horario: el mismo orden que
    # "asignar horario" (al revés, dos administradores se podían trabar).
    _candado()
    if d.horario_id is not None:
        # Bloqueado: si lo desactivan en este momento, se espera y se vuelve a revisar.
        horario = Horario.objects.select_for_update().filter(pk=d.horario_id, activo=True).first()
        if horario is None:
            errores["horario"] = "Elige un horario activo de la lista."
    if errores or persona is None or empresa is None or puesto is None:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    _candado()
    otro = nombre_repetido(persona.nombre_completo)
    if otro is not None:
        reciente = MovimientoEmpleado.objects.filter(
            empleado=otro,
            tipo=TipoMovimiento.ALTA,
            autor=actor,
            creada_en__gte=timezone.now() - _VENTANA_DOBLE_ENVIO,
        ).exists()
        if reciente and otro.nombre_completo == persona.nombre_completo:
            raise YaGuardado(otro)
        raise DatosInvalidos(
            "Ya hay una persona activa con ese nombre completo: cada quien checa con su"
            " nombre, así que no se puede repetir. Revisa si ya estaba registrada.",
            "nombre_completo",
        )
    e = Empleado.objects.create(
        nombre_completo=persona.nombre_completo,
        tipo=persona.tipo,
        empresa=empresa,
        puesto=puesto,
        telefono=persona.telefono,
        fecha_nacimiento=persona.fecha_nacimiento,
        genero=persona.genero,
        fecha_alta=d.fecha_alta,
    )
    AsignacionPuesto.objects.create(
        empleado=e, puesto=puesto, vigente_desde=d.fecha_alta, autor=actor
    )
    if horario is not None:
        AsignacionHorario.objects.create(
            empleado=e, horario=horario, vigente_desde=d.fecha_alta, autor=actor
        )
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.ALTA, fecha=d.fecha_alta, autor=actor
    )
    _bitacora(
        "EMPLEADO_ALTA",
        e,
        {"puesto": puesto.pk, "empresa": empresa.pk, "horario": horario.pk if horario else None},
        actor,
        ip,
    )
    return e


@sensitive_variables()
@transaction.atomic
def cambiar_datos(pk: int, d: DatosPersona, actor: User, ip: str | None = None) -> list[str]:
    """Guarda lo que cambió y dice qué campos fueron (vacío: nada cambió)."""
    _candado()
    e = Empleado.objects.select_for_update().filter(pk=pk).first()
    if e is None:
        raise DatosInvalidos("Esa persona ya no existe.")
    persona = _revisar_persona(d, e.fecha_alta)
    cambiados = [c for c in CAMPOS_EDITABLES if getattr(persona, c) != getattr(e, c)]
    if not cambiados:
        return []
    sigue = e.fecha_baja is None or e.fecha_baja >= hoy_mas_atrasado()
    if "nombre_completo" in cambiados and sigue:
        otro = nombre_repetido(persona.nombre_completo, excepto=e.pk)
        if otro is not None:
            raise DatosInvalidos(
                "Ya hay otra persona activa con ese nombre completo.", "nombre_completo"
            )
    for c in cambiados:
        setattr(e, c, getattr(persona, c))
    e.save(update_fields=[*cambiados, "nombre_normalizado", "actualizado_en"])
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.DATOS, campos=cambiados, autor=actor
    )
    _bitacora("EMPLEADO_DATOS", e, {"campos": cambiados}, actor, ip)
    return cambiados


# --- Baja y cambio de puesto (parte 7b2, D-112, D-113) -----------------------------


@sensitive_variables()
def revisar_motivo(texto: str) -> str:
    motivo = limpiar(texto)
    if not tiene_palabra(motivo):
        raise DatosInvalidos(
            "Escribe el motivo con al menos una palabra de 3 letras o más.", "motivo"
        )
    if len(motivo) > MOTIVO_MOVIMIENTO_MAXIMO:
        raise DatosInvalidos(
            f"El motivo debe tener a lo más {MOTIVO_MOVIMIENTO_MAXIMO} caracteres.", "motivo"
        )
    return motivo


def _con_candado(pk: int) -> Empleado:
    _candado()
    e = Empleado.objects.select_related("puesto").select_for_update(of=("self",)).filter(pk=pk)
    encontrado: Empleado | None = e.first()
    if encontrado is None:
        raise DatosInvalidos("Esa persona ya no existe.")
    return encontrado


def _reciente(e: Empleado, tipo: str, actor: User, fecha: date | None) -> bool:
    """El mismo movimiento recién guardado por el mismo administrador: doble envío."""
    return MovimientoEmpleado.objects.filter(
        empleado=e,
        tipo=tipo,
        autor=actor,
        fecha=fecha,
        creada_en__gte=timezone.now() - _VENTANA_DOBLE_ENVIO,
    ).exists()


@sensitive_variables()
@transaction.atomic
def dar_de_baja(
    pk: int, fecha: date, texto_motivo: str, actor: User, ip: str | None = None
) -> Empleado:
    """Último día de trabajo: desde el día siguiente el celular ya no la reconoce."""
    from asistencia.personal.servicios import vigentes as vacaciones_vigentes
    from asistencia.registros.calculo import dias_con_checadas

    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    e = _con_candado(pk)
    if e.fecha_baja is not None:
        if e.fecha_baja == fecha and _reciente(e, TipoMovimiento.BAJA, actor, fecha):
            raise YaGuardado(e)
        raise DatosInvalidos(
            f"Ya tiene baja desde el {e.fecha_baja:%d/%m/%Y}. Para cambiarla, deshaz la baja."
        )
    maximo = hoy() + timedelta(days=DIAS_ADELANTE_ALTA)
    if not (e.fecha_alta <= fecha <= maximo):
        errores["fecha"] = (
            f"Debe ser desde su ingreso ({e.fecha_alta:%d/%m/%Y}) y a lo más"
            f" {DIAS_ADELANTE_ALTA} días adelante."
        )
    elif dias := dias_con_checadas(e, fecha + timedelta(days=1), hoy() + timedelta(days=2)):
        errores["fecha"] = (
            f"Tiene checadas después de esa fecha (la primera, el {dias[0]:%d/%m/%Y}):"
            " anúlalas antes o elige una fecha posterior."
        )
    elif vacaciones_vigentes().filter(empleado=e, ultimo_dia__gt=fecha).exists():
        errores["fecha"] = "Tiene vacaciones después de esa fecha: cancélalas antes."
    elif cambio := AsignacionPuesto.objects.filter(empleado=e, vigente_desde__gt=fecha).first():
        errores["fecha"] = (
            f"Tiene un cambio de puesto desde el {cambio.vigente_desde:%d/%m/%Y}:"
            " la baja debe ser ese día o después."
        )
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    e.fecha_baja = fecha
    e.save(update_fields=["fecha_baja", "actualizado_en"])
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.BAJA, fecha=fecha, motivo=motivo, autor=actor
    )
    _bitacora("EMPLEADO_BAJA", e, {"fecha": fecha.isoformat()}, actor, ip)
    return e


@sensitive_variables()
@transaction.atomic
def deshacer_baja(pk: int, texto_motivo: str, actor: User, ip: str | None = None) -> Empleado:
    motivo = revisar_motivo(texto_motivo)
    e = _con_candado(pk)
    if e.fecha_baja is None:
        if MovimientoEmpleado.objects.filter(
            empleado=e,
            tipo=TipoMovimiento.BAJA_DESHECHA,
            autor=actor,
            creada_en__gte=timezone.now() - _VENTANA_DOBLE_ENVIO,
        ).exists():
            raise YaGuardado(e)
        raise DatosInvalidos("No tiene baja.")
    # Vuelve a checar con su nombre: no puede chocar con alguien activo (D-111, D-118).
    if nombre_repetido(e.nombre_completo, excepto=e.pk) is not None:
        raise DatosInvalidos(
            "Ya hay otra persona activa con el mismo nombre completo: cambia uno de los"
            " dos nombres antes de deshacer la baja."
        )
    antes = e.fecha_baja
    e.fecha_baja = None
    e.save(update_fields=["fecha_baja", "actualizado_en"])
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.BAJA_DESHECHA, fecha=antes, motivo=motivo, autor=actor
    )
    _bitacora("EMPLEADO_BAJA_DESHECHA", e, {"fecha": antes.isoformat()}, actor, ip)
    return e


def puesto_en(e: Empleado, fecha: date) -> Puesto:
    """Puesto que tenía en ``fecha`` según su historial (o el actual, sin historial)."""
    a = (
        AsignacionPuesto.objects.filter(empleado=e, vigente_desde__lte=fecha)
        .select_related("puesto")
        .order_by("-vigente_desde", "-creada_en")
        .first()
    )
    return e.puesto if a is None else a.puesto


def cambio_siguiente(e: Empleado, desde: date) -> AsignacionPuesto | None:
    """El cambio de puesto que sigue a ``desde``: hasta ahí vale uno con fecha anterior."""
    return (
        AsignacionPuesto.objects.filter(empleado=e, vigente_desde__gt=desde)
        .select_related("puesto")
        .order_by("vigente_desde", "creada_en")
        .first()
    )


@sensitive_variables()
@transaction.atomic
def cambiar_puesto(
    pk: int,
    puesto_id: int,
    desde: date,
    texto_motivo: str,
    actor: User,
    ip: str | None = None,
) -> Empleado:
    """Desde hoy o una fecha pasada (D-112). Cada día se calcula en la zona del puesto
    que tenía ese día; las checadas ya hechas conservan su puesto."""
    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    e = _con_candado(pk)
    nuevo = Puesto.objects.filter(pk=puesto_id, activo=True).first()
    if nuevo is None:
        errores["puesto"] = "Elige un puesto activo."
    # "Hoy" en la zona más atrasada: la fecha ya llegó en todos los puestos, así
    # que el puesto actual no cambia antes de tiempo (D-112, D-120).
    if not (e.fecha_alta <= desde <= hoy_mas_atrasado()):
        errores["desde"] = (
            f"Debe ser hoy o una fecha pasada, desde su ingreso ({e.fecha_alta:%d/%m/%Y})."
        )
    elif e.fecha_baja is not None and desde > e.fecha_baja:
        errores["desde"] = f"Tiene baja desde el {e.fecha_baja:%d/%m/%Y}."
    if not errores and nuevo is not None and puesto_en(e, desde).pk == nuevo.pk:
        if _reciente(e, TipoMovimiento.CAMBIO_PUESTO, actor, desde):
            raise YaGuardado(e)
        errores["puesto"] = "Ese día ya estaba en ese puesto."
    if errores or nuevo is None:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    anterior = puesto_en(e, desde)
    # Sin historial (datos de antes): primero, su puesto actual desde su ingreso.
    if not AsignacionPuesto.objects.filter(empleado=e).exists():
        AsignacionPuesto.objects.create(
            empleado=e, puesto=e.puesto, vigente_desde=e.fecha_alta, autor=actor
        )
    AsignacionPuesto.objects.create(empleado=e, puesto=nuevo, vigente_desde=desde, autor=actor)
    actual = (
        AsignacionPuesto.objects.filter(empleado=e)
        .order_by("-vigente_desde", "-creada_en")
        .values_list("puesto_id", flat=True)
        .first()
    )
    if actual is not None and actual != e.puesto_id:
        e.puesto_id = actual
        e.save(update_fields=["puesto", "actualizado_en"])
    MovimientoEmpleado.objects.create(
        empleado=e, tipo=TipoMovimiento.CAMBIO_PUESTO, fecha=desde, motivo=motivo, autor=actor
    )
    _bitacora(
        "EMPLEADO_PUESTO",
        e,
        {"antes": anterior.pk, "despues": nuevo.pk, "desde": desde.isoformat()},
        actor,
        ip,
    )
    return e


@dataclass(frozen=True, slots=True)
class EfectoIngreso:
    """Lo que cambia al corregir la fecha de ingreso (D-155), para mostrarlo antes de guardar.

    ``dias``: los que se agregan al cálculo (hacia atrás) o se quitan (hacia adelante).
    Hacia atrás, ``puesto`` y ``horario`` son los de su ingreso, que se extienden a
    los días agregados (``horario`` ``None``: entró sin horario y quedan sin calcular).
    """

    antes: date
    despues: date
    dias: int
    hacia_atras: bool
    dias_con_checadas: int
    puesto: Puesto
    horario: Horario | None


def _horario_en(e: Empleado, fecha: date) -> Horario | None:
    a = (
        AsignacionHorario.objects.filter(empleado=e, vigente_desde__lte=fecha)
        .select_related("horario")
        .order_by(*[f"-{c}" for c in ORDEN_HORARIO])
        .first()
    )
    return None if a is None else a.horario


def revisar_ingreso(e: Empleado, fecha: date) -> EfectoIngreso:
    """Revisa la fecha de ingreso nueva sin guardar nada. ``DatosInvalidos`` si no se puede."""
    from asistencia.personal.servicios import vigentes as vacaciones_vigentes
    from asistencia.registros.calculo import ajustes_de_falta, dias_con_checadas

    def no(mensaje: str) -> DatosInvalidos:
        return DatosInvalidos(mensaje, "fecha")

    if fecha == e.fecha_alta:
        raise no("Esa ya es su fecha de ingreso.")
    if not (date(2020, 1, 1) <= fecha <= hoy() + timedelta(days=DIAS_ADELANTE_ALTA)):
        raise no(
            "La fecha de ingreso debe ser desde 2020 y a lo más"
            f" {DIAS_ADELANTE_ALTA} días adelante."
        )
    if e.fecha_baja is not None and fecha > e.fecha_baja:
        raise no(f"Debe ser antes de su baja ({e.fecha_baja:%d/%m/%Y}).")
    if e.fecha_nacimiento is not None and fecha <= e.fecha_nacimiento:
        raise no("Debe ser después de su fecha de nacimiento.")
    if fecha < e.fecha_alta:
        hasta = e.fecha_alta - timedelta(days=1)
        return EfectoIngreso(
            e.fecha_alta,
            fecha,
            (e.fecha_alta - fecha).days,
            True,
            len(dias_con_checadas(e, fecha, hasta)),
            puesto_en(e, e.fecha_alta),
            _horario_en(e, e.fecha_alta),
        )
    # Hacia adelante: los días que dejan de contar no pueden tener nada que suponga
    # que ya trabajaba. Las checadas no se borran (valor legal): se aclaran antes.
    hasta = fecha - timedelta(days=1)
    if dias := dias_con_checadas(e, e.fecha_alta, hasta):
        raise no(
            f"Tiene registros desde el {dias[0]:%d/%m/%Y}: la fecha de ingreso no puede ser"
            " después. Si esas checadas son un error, anúlalas antes desde su historial."
        )
    if vacaciones_vigentes().filter(empleado=e, primer_dia__lt=fecha).exists():
        raise no("Tiene vacaciones antes de esa fecha: cancélalas antes.")
    if ajustes := sorted(f for _, f in ajustes_de_falta([e.pk], e.fecha_alta, hasta)):
        raise no(
            f"Tiene una falta marcada o quitada el {ajustes[0]:%d/%m/%Y}: deshaz ese ajuste antes."
        )
    for modelo, que in ((AsignacionPuesto, "puesto"), (AsignacionHorario, "horario")):
        cambio = (
            modelo.objects.filter(
                empleado=e, vigente_desde__gt=e.fecha_alta, vigente_desde__lt=fecha
            )
            .order_by("vigente_desde")
            .first()
        )
        if cambio is not None:
            raise no(
                f"Tiene un cambio de {que} desde el {cambio.vigente_desde:%d/%m/%Y}:"
                " la fecha de ingreso debe ser ese día o antes."
            )
    return EfectoIngreso(
        e.fecha_alta,
        fecha,
        (fecha - e.fecha_alta).days,
        False,
        0,
        puesto_en(e, fecha),
        _horario_en(e, fecha),
    )


@sensitive_variables()
@transaction.atomic
def corregir_ingreso(
    pk: int,
    fecha: date,
    texto_motivo: str,
    actor: User,
    ip: str | None = None,
    *,
    esperada: date | None = None,
) -> EfectoIngreso:
    """Corrige una fecha de ingreso mal capturada (D-155). Hacia atrás agrega al historial
    el puesto y el horario con que entró, desde la fecha nueva; no edita nada anterior.

    ``esperada``: la fecha de ingreso que vio quien confirmó; si cambió en medio, no se
    guarda (otro administrador la corrigió mientras se revisaba)."""
    errores: dict[str, str] = {}
    try:
        motivo = revisar_motivo(texto_motivo)
    except DatosInvalidos as ex:
        errores.update(ex.errores)
        motivo = ""
    e = _con_candado(pk)
    if e.fecha_alta == fecha and _reciente(e, TipoMovimiento.CAMBIO_INGRESO, actor, fecha):
        raise YaGuardado(e)
    if esperada is not None and e.fecha_alta != esperada:
        raise DatosInvalidos(
            f"La fecha de ingreso cambió mientras revisabas: ahora es el {e.fecha_alta:%d/%m/%Y}."
            " Revisa de nuevo."
        )
    try:
        efecto = revisar_ingreso(e, fecha)
    except DatosInvalidos as ex:
        errores = {**ex.errores, **errores}
    if errores:
        campo, mensaje = next(iter(errores.items()))
        raise DatosInvalidos(mensaje, campo, errores)
    if efecto.hacia_atras:
        AsignacionPuesto.objects.create(
            empleado=e, puesto=efecto.puesto, vigente_desde=fecha, autor=actor
        )
        if efecto.horario is not None:
            AsignacionHorario.objects.create(
                empleado=e, horario=efecto.horario, vigente_desde=fecha, autor=actor
            )
    e.fecha_alta = fecha
    e.save(update_fields=["fecha_alta", "actualizado_en"])
    MovimientoEmpleado.objects.create(
        empleado=e,
        tipo=TipoMovimiento.CAMBIO_INGRESO,
        fecha=fecha,
        fecha_anterior=efecto.antes,
        motivo=motivo,
        autor=actor,
    )
    _bitacora(
        "EMPLEADO_INGRESO",
        e,
        {"antes": efecto.antes.isoformat(), "despues": fecha.isoformat()},
        actor,
        ip,
    )
    return efecto
