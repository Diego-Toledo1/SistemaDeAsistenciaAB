"""Identificar al empleado y registrar su checada desde el celular del puesto.

El celular solo aporta el nombre escrito, el botón que mostró y, si hay
permiso, la ubicación. El puesto sale del celular activado y la hora, del
servidor.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.configuracion.models import SinConfiguracion, reglas_vigentes
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.identificacion import (
    Candidato,
    ResultadoIdentificacion,
    normalizar_nombre,
    resolver_empleado,
)
from asistencia.dominio.jornada import (
    SECUENCIA,
    SecuenciaInvalida,
    TipoChecada,
    siguiente_checada,
)
from asistencia.dominio.reglas import ReglasInvalidas
from asistencia.dominio.tiempo import a_local, fecha_local
from asistencia.personal.models import Empleado
from asistencia.registros.models import AccionCorreccion, Checada, Correccion, MensajeDuda
from asistencia.seguridad import limites
from asistencia.seguridad.limites import Intento

logger = logging.getLogger(__name__)

AMBITO_NOMBRE = "nombre"
_SAL_FICHA = "asistencia.ficha"
# Otra sal: la ficha de la duda no sirve para checar, ni al revés.
_SAL_DUDA = "asistencia.duda"
_PRECISION_MAXIMA_M = 1_000_000
_LARGO_NUMERO = 40
_LARGO_FICHA = 300
_RESTRICCIONES_DE_REPETICION = {"registros_checada_id_solicitud_key", "checada_una_por_tipo_y_dia"}


class ErrorDeChecada(Exception):
    """No se registró nada."""


class NombreNoEncontrado(ErrorDeChecada):
    pass


class NombreHomonimo(ErrorDeChecada):
    """Varios empleados con ese nombre y el puesto no los distingue (D-029)."""


class DemasiadosIntentos(ErrorDeChecada):
    pass


class FichaInvalida(ErrorDeChecada):
    """La ficha venció, fue alterada o es de otro celular: hay que volver a empezar."""


class CelularNoValido(ErrorDeChecada):
    """El celular se revocó o su puesto se desactivó."""


class CelularSuspendido(ErrorDeChecada):
    """El celular está suspendido (D-127): vuelve a funcionar al reactivarlo."""


class EmpleadoNoActivo(ErrorDeChecada):
    pass


class PantallaDesactualizada(ErrorDeChecada):
    """El botón que mostró el celular ya no es el que toca."""


class DemasiadoPronto(ErrorDeChecada):
    """Todavía no pasa el tiempo mínimo desde su checada anterior (D-044)."""


class FalloAlGuardar(ErrorDeChecada):
    """La base rechazó la checada por otro motivo: es un error del sistema."""


class SolicitudInvalida(ErrorDeChecada):
    """El identificador de la solicitud ya se usó para otra checada."""


class JornadaInconsistente(ErrorDeChecada):
    """Las checadas del día no siguen el orden: lo revisa un administrador."""


@dataclass(frozen=True)
class UltimaChecada:
    tipo: TipoChecada
    hora_local: datetime


@dataclass(frozen=True)
class PermisoDuda:
    """Puede enviar una duda (D-063, D-101): tiene entrada hoy y todavía no su salida."""

    ficha: str = field(repr=False)
    limite: int
    # Las que le quedan hoy; con 0 el celular avisa sin pedir el texto.
    restantes: int


@dataclass(frozen=True)
class EmpleadoIdentificado:
    ficha: str = field(repr=False)
    nombre: str = field(repr=False)
    # El título del celular es el de la empresa de la persona (D-078, D-080).
    empresa: str
    # Con homónimos, para que la persona vea si la confundieron (D-045).
    puesto: str | None = field(repr=False)
    # ``None``: la jornada de hoy ya terminó, o acaba de checar (``reciente``).
    siguiente: TipoChecada | None
    reciente: UltimaChecada | None
    duda: PermisoDuda | None = None


@dataclass(frozen=True)
class Ubicacion:
    latitud: Decimal = field(repr=False)
    longitud: Decimal = field(repr=False)
    precision_m: int | None = None


@dataclass(frozen=True)
class ChecadaRegistrada:
    checada: Checada
    hora_local: datetime
    # La misma solicitud ya se había registrado (reintento de red).
    repetida: bool


def _decimal(valor: object) -> Decimal | None:
    """Número finito de tamaño razonable, o ``None``. El dato viene del celular."""
    if isinstance(valor, bool) or not isinstance(valor, int | float | str):
        return None
    try:
        texto = str(valor)
        if len(texto) > _LARGO_NUMERO:
            return None
        numero = Decimal(texto)
        # ``adjusted`` evita operar con exponentes enormes, que desbordan.
        return numero if numero.is_finite() and abs(numero.adjusted()) <= 30 else None
    except (ArithmeticError, ValueError):
        return None


@sensitive_variables()
def leer_ubicacion(latitud: object, longitud: object, precision: object) -> Ubicacion | None:
    """La ubicación que manda el celular, o ``None`` si falta o no es válida.

    Una ubicación mala no impide checar: se registra sin ella.
    """
    lat, lon, metros = _decimal(latitud), _decimal(longitud), _decimal(precision)
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        return None
    if metros is not None and not 0 <= metros <= _PRECISION_MAXIMA_M:
        metros = None
    seis = Decimal("0.000001")
    return Ubicacion(
        lat.quantize(seis), lon.quantize(seis), None if metros is None else round(metros)
    )


def _nombre_puesto(puesto: Puesto) -> str:
    # El nombre solo es único dentro del servicio.
    return f"{puesto.nombre} ({puesto.servicio})"


def _zona(dispositivo: Dispositivo) -> ZoneInfo:
    return ZoneInfo(dispositivo.puesto.zona_horaria)


def _tipos_manuales(empleado_id: int, fecha: date) -> set[str]:
    """Tipos de los registros manuales vigentes (no anulados) del día, cada uno en su zona."""
    inicio = datetime.combine(fecha - timedelta(days=1), time.min, tzinfo=UTC)
    fin = datetime.combine(fecha + timedelta(days=2), time.min, tzinfo=UTC)
    return {
        tipo
        for tipo, instante, zona in Correccion.objects.filter(
            empleado_id=empleado_id,
            accion=AccionCorreccion.AGREGAR,
            instante_corregido__range=(inicio, fin),
        )
        .exclude(correcciones__accion=AccionCorreccion.ANULAR)
        .values_list("tipo", "instante_corregido", "zona_horaria")
        if tipo and instante and zona and fecha_local(instante, ZoneInfo(zona)) == fecha
    }


def _siguiente(empleado_id: int, fecha: date) -> TipoChecada | None:
    # Hay a lo más una por tipo y día: se ordenan por la secuencia y no por la
    # hora, para que un ajuste del reloj del servidor no deje trabado al empleado.
    # Cuentan también los registros manuales del panel (parte 5b): si el
    # administrador registró la entrada, el celular ofrece lo que sigue.
    del_celular = Checada.objects.filter(empleado_id=empleado_id, fecha_local=fecha)
    tipos = sorted(
        (
            TipoChecada(t)
            for t in set(del_celular.values_list("tipo", flat=True))
            | _tipos_manuales(empleado_id, fecha)
        ),
        key=SECUENCIA.index,
    )
    try:
        return siguiente_checada(tipos)
    except SecuenciaInvalida as error:
        logger.error("Jornada inconsistente (empleado=%s, fecha=%s)", empleado_id, fecha)
        raise JornadaInconsistente from error


def _reciente(empleado_id: int, ahora: datetime, hoy: date) -> UltimaChecada | None:
    """Su última checada, si todavía no pasa el tiempo mínimo (D-044)."""
    try:
        minimo = timedelta(minutes=reglas_vigentes(hoy).minutos_entre_checadas)
    except (SinConfiguracion, ReglasInvalidas):
        # Una configuración mala no debe impedir que la gente cheque.
        logger.error("Sin reglas válidas para %s: no se aplica el tiempo mínimo", hoy)
        return None
    # Un desfase corto del reloj no anula el mínimo; uno largo no traba a nadie.
    checada = (
        Checada.objects.filter(
            empleado_id=empleado_id,
            registrada_en__gt=ahora - minimo,
            registrada_en__lte=ahora + minimo,
        )
        .order_by("-registrada_en")
        .first()
    )
    return _ultima(checada) if checada else None


def _ultima(checada: Checada) -> UltimaChecada:
    return UltimaChecada(TipoChecada(checada.tipo), _hora_local(checada))


def _hora_local(checada: Checada) -> datetime:
    return a_local(checada.registrada_en, ZoneInfo(checada.zona_horaria))


def en_jornada(empleado_id: int, fecha: date) -> bool:
    """Ya registró su entrada del día y todavía no su salida."""
    try:
        siguiente = _siguiente(empleado_id, fecha)
    except JornadaInconsistente:
        return False
    return siguiente not in (TipoChecada.ENTRADA, None)


def dudas_por_dia(fecha: date) -> int | None:
    """Límite configurado (D-101); ``None`` si no hay reglas válidas."""
    try:
        return reglas_vigentes(fecha).dudas_por_dia
    except (SinConfiguracion, ReglasInvalidas):
        logger.error("Sin reglas válidas para %s: no se reciben dudas", fecha)
        return None


def dudas_enviadas(empleado_id: int, fecha: date) -> int:
    return MensajeDuda.objects.filter(empleado_id=empleado_id, fecha_local=fecha).count()


def _permiso_duda(
    dispositivo: Dispositivo, empleado_id: int, hoy: date, siguiente: TipoChecada | None
) -> PermisoDuda | None:
    if siguiente in (TipoChecada.ENTRADA, None):  # sin entrada, o ya salió (D-101)
        return None
    limite = dudas_por_dia(hoy)
    if not limite:  # sin reglas, o 0: el botón no aparece
        return None
    ficha = signing.dumps(
        {"c": str(dispositivo.pk), "e": empleado_id, "f": hoy.isoformat()}, salt=_SAL_DUDA
    )
    return PermisoDuda(ficha, limite, max(0, limite - dudas_enviadas(empleado_id, hoy)))


def leer_ficha_duda(dispositivo: Dispositivo, ficha: str, max_age: int | None) -> tuple[int, date]:
    """Empleado y día de la ficha de duda; lanza ``FichaInvalida``."""
    if not isinstance(ficha, str) or len(ficha) > _LARGO_FICHA or not ficha.isascii():
        raise FichaInvalida
    try:
        datos = signing.loads(ficha, salt=_SAL_DUDA, max_age=max_age)
    except signing.BadSignature as error:  # incluye la vencida
        raise FichaInvalida from error
    if datos["c"] != str(dispositivo.pk):
        raise FichaInvalida
    return int(datos["e"]), date.fromisoformat(datos["f"])


def _crear_ficha(dispositivo: Dispositivo, empleado_id: int) -> str:
    return signing.dumps({"c": str(dispositivo.pk), "e": empleado_id}, salt=_SAL_FICHA)


def _leer_ficha(dispositivo: Dispositivo, ficha: str, max_age: int | None) -> int:
    if not isinstance(ficha, str) or len(ficha) > _LARGO_FICHA or not ficha.isascii():
        raise FichaInvalida
    try:
        datos = signing.loads(ficha, salt=_SAL_FICHA, max_age=max_age)
    except signing.BadSignature as error:  # incluye la vencida
        raise FichaInvalida from error
    if datos["c"] != str(dispositivo.pk):
        raise FichaInvalida
    return int(datos["e"])


def _nombre_rechazado(dispositivo: Dispositivo, intento: Intento, ip: str | None) -> None:
    # Nunca se guarda lo que se escribió.
    logger.warning("Nombre no encontrado (celular=%s, ip=%s)", dispositivo.pk, ip)
    if intento is Intento.ULTIMO:
        Bitacora.objects.create(
            accion="ACCESO_BLOQUEADO",
            objeto_tipo="Dispositivo",
            objeto_id=str(dispositivo.pk),
            detalle={"ambito": AMBITO_NOMBRE},
            ip=ip,
        )


@sensitive_variables()
def identificar(
    dispositivo: Dispositivo, nombre: str, ip: str | None = None
) -> EmpleadoIdentificado:
    """Reconoce el nombre escrito y dice qué botón le toca (P-002)."""
    normalizado = normalizar_nombre(nombre)
    if not normalizado:  # oprimir "Continuar" sin escribir no gasta el límite
        raise NombreNoEncontrado
    clave = str(dispositivo.pk)
    intento = limites.intentar(AMBITO_NOMBRE, clave)
    if intento is Intento.BLOQUEADO:
        raise DemasiadosIntentos
    ahora = timezone.now()
    hoy = fecha_local(ahora, _zona(dispositivo))
    encontrados = {
        e.pk: e
        for e in Empleado.objects.select_related(
            "empresa", "puesto__servicio__ciudad__zona"
        ).filter(
            Q(fecha_baja__isnull=True) | Q(fecha_baja__gte=hoy),
            nombre_normalizado=normalizado,
            fecha_alta__lte=hoy,
        )
    }
    candidatos = [Candidato(e.pk, e.puesto_id) for e in encontrados.values()]
    resultado = resolver_empleado(candidatos, dispositivo.puesto_id)
    if resultado.resultado is ResultadoIdentificacion.NO_ENCONTRADO:
        _nombre_rechazado(dispositivo, intento, ip)
        raise NombreNoEncontrado
    # Solo cuentan los no encontrados; acertar uno no perdona los anteriores.
    limites.devolver(AMBITO_NOMBRE, clave)
    if resultado.resultado is ResultadoIdentificacion.HOMONIMO:
        raise NombreHomonimo
    empleado = next(e for e in encontrados.values() if e.pk == resultado.empleado_id)
    siguiente = _siguiente(empleado.pk, hoy)
    reciente = _reciente(empleado.pk, ahora, hoy)
    return EmpleadoIdentificado(
        ficha=_crear_ficha(dispositivo, empleado.pk),
        nombre=empleado.nombre_completo,
        empresa=empleado.empresa.nombre,
        puesto=_nombre_puesto(empleado.puesto) if len(candidatos) > 1 else None,
        siguiente=None if reciente else siguiente,
        reciente=reciente,
        duda=_permiso_duda(dispositivo, empleado.pk, hoy, siguiente),
    )


def _ya_registrada(
    dispositivo: Dispositivo, empleado_id: int, tipo: TipoChecada, id_solicitud: uuid.UUID
) -> ChecadaRegistrada | None:
    checada = Checada.objects.filter(id_solicitud=id_solicitud).first()
    if checada is None:
        return None
    if (checada.dispositivo_id, checada.empleado_id, checada.tipo) != (
        dispositivo.pk,
        empleado_id,
        tipo.value,
    ):
        raise SolicitudInvalida
    return ChecadaRegistrada(checada, _hora_local(checada), repetida=True)


@sensitive_variables()
def registrar_checada(
    dispositivo: Dispositivo,
    ficha: str,
    tipo_esperado: TipoChecada,
    id_solicitud: uuid.UUID,
    ubicacion: Ubicacion | None = None,
) -> ChecadaRegistrada:
    """Registra la checada que toca. Lanza ``ErrorDeChecada`` si no registra nada."""
    empleado_id = _leer_ficha(dispositivo, ficha, max_age=None)
    try:
        with transaction.atomic():
            return _registrar(
                dispositivo, empleado_id, ficha, tipo_esperado, id_solicitud, ubicacion
            )
    except IntegrityError as error:
        diagnostico = getattr(error.__cause__, "diag", None)
        restriccion = getattr(diagnostico, "constraint_name", None)
        if restriccion not in _RESTRICCIONES_DE_REPETICION:
            # Sin el mensaje original: PostgreSQL incluye la fila, con la ubicación.
            logger.error("La base rechazó una checada (restricción=%s)", restriccion)
            raise FalloAlGuardar from None
        # La misma solicitud llegó a la vez para otro empleado o celular.
        logger.warning("Checada rechazada por la base (celular=%s)", dispositivo.pk)
        raise SolicitudInvalida from None


@sensitive_variables()
def _registrar(
    dispositivo: Dispositivo,
    empleado_id: int,
    ficha: str,
    tipo: TipoChecada,
    id_solicitud: uuid.UUID,
    ubicacion: Ubicacion | None,
) -> ChecadaRegistrada:
    # Se relee bloqueado: pudo revocarse después de que empezó la petición.
    celular = (
        Dispositivo.objects.select_for_update(of=("self",), no_key=True)
        .select_related("puesto")
        .filter(pk=dispositivo.pk, revocado_en__isnull=True, puesto__activo=True)
        .first()
    )
    if celular is None:
        raise CelularNoValido
    # Dos celulares no registran a la vez al mismo empleado.
    empleado = Empleado.objects.select_for_update(no_key=True).filter(pk=empleado_id).first()
    if empleado is None:
        raise EmpleadoNoActivo

    # Antes de ver si la ficha venció: un reintento tardío de algo que sí se
    # registró debe confirmarlo, no invitar al empleado a checar otra vez.
    anterior = _ya_registrada(celular, empleado_id, tipo, id_solicitud)
    if anterior is not None:
        return anterior
    # Suspendido después de confirmar: confirmar no registra nada nuevo (D-128).
    if celular.suspendido:
        raise CelularSuspendido
    _leer_ficha(celular, ficha, max_age=settings.CELULAR_FICHA_SEGUNDOS)

    ahora = timezone.now()
    hoy = fecha_local(ahora, _zona(celular))
    if not empleado.activo_en(hoy):
        raise EmpleadoNoActivo
    if _siguiente(empleado_id, hoy) is not tipo:
        raise PantallaDesactualizada
    if _reciente(empleado_id, ahora, hoy) is not None:
        raise DemasiadoPronto
    checada = Checada.objects.create(
        empleado=empleado,
        dispositivo=celular,
        puesto=celular.puesto,
        zona_horaria=celular.puesto.zona_horaria,
        fuera_de_puesto=empleado.puesto_id != celular.puesto_id,
        tipo=tipo.value,
        registrada_en=ahora,
        fecha_local=hoy,
        latitud=ubicacion.latitud if ubicacion else None,
        longitud=ubicacion.longitud if ubicacion else None,
        precision_m=ubicacion.precision_m if ubicacion else None,
        id_solicitud=id_solicitud,
    )
    return ChecadaRegistrada(checada, _hora_local(checada), repetida=False)
