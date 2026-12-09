"""Rutas JSON de las pantallas del empleado.

El middleware ya exigió un celular activado; el puesto sale de él. Las
respuestas de error solo llevan un código: el texto lo pone la pantalla.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.urls import path
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_POST

from asistencia.celular.acceso import celular_de
from asistencia.comun.ip import ip_cliente
from asistencia.dominio.identificacion import LONGITUD_MAXIMA
from asistencia.dominio.jornada import TipoChecada
from asistencia.registros import dudas, servicios

logger = logging.getLogger(__name__)

_CUERPO_MAXIMO = 8192

_ERRORES: dict[type[servicios.ErrorDeChecada], tuple[int, str]] = {
    servicios.NombreNoEncontrado: (422, "nombre_no_encontrado"),
    servicios.NombreHomonimo: (422, "homonimo"),
    servicios.DemasiadosIntentos: (429, "demasiados_intentos"),
    servicios.FichaInvalida: (422, "ficha_invalida"),
    servicios.CelularNoValido: (401, "no_autorizado"),
    servicios.CelularSuspendido: (423, "suspendido"),
    servicios.EmpleadoNoActivo: (422, "empleado_no_activo"),
    servicios.PantallaDesactualizada: (422, "pantalla_desactualizada"),
    servicios.DemasiadoPronto: (422, "demasiado_pronto"),
    servicios.SolicitudInvalida: (422, "solicitud_invalida"),
    servicios.JornadaInconsistente: (422, "jornada_inconsistente"),
    servicios.FalloAlGuardar: (500, "fallo"),
    dudas.DudaNoPermitida: (422, "duda_no_permitida"),
    dudas.DudaInvalida: (422, "duda_invalida"),
    dudas.LimiteDeDudas: (422, "limite_dudas"),
}
# Lo que se acepta antes de limpiar el texto; el límite real (300) va después.
_DUDA_CRUDA_MAXIMA = 2000


class PeticionInvalida(Exception):
    pass


def hora_12(hora: datetime) -> str:
    """``3:04 p.m.`` (D-049)."""
    return f"{hora.hour % 12 or 12}:{hora.minute:02d} {'a.m.' if hora.hour < 12 else 'p.m.'}"


@sensitive_variables()
def _leer(request: HttpRequest) -> dict[str, Any]:
    if request.content_type != "application/json" or len(request.body) > _CUERPO_MAXIMO:
        raise PeticionInvalida
    try:
        datos = json.loads(request.body)
    except (ValueError, RecursionError):
        raise PeticionInvalida from None
    if not isinstance(datos, dict):
        raise PeticionInvalida
    return datos


def _texto(datos: dict[str, Any], clave: str, maximo: int) -> str:
    valor = datos.get(clave)
    if not isinstance(valor, str) or len(valor) > maximo:
        raise PeticionInvalida
    return valor


def _respuesta(datos: dict[str, Any], estado: int = 200) -> JsonResponse:
    # La pantalla pone su reloj con la hora del servidor.
    ahora = int(timezone.now().timestamp() * 1000)
    return JsonResponse({**datos, "ahora": ahora}, status=estado)


def _error(error: servicios.ErrorDeChecada) -> JsonResponse:
    estado, codigo = _ERRORES[type(error)]
    datos: dict[str, Any] = {"error": codigo}
    if isinstance(error, servicios.DemasiadosIntentos):
        datos["minutos"] = settings.LIMITES_INTENTOS[servicios.AMBITO_NOMBRE]["bloqueo_min"]
    if isinstance(error, dudas.LimiteDeDudas):
        datos["limite"] = error.limite
    return _respuesta(datos, estado)


_INVALIDA = {"error": "peticion_invalida"}


@require_POST
@sensitive_variables()
def identificar(request: HttpRequest) -> JsonResponse:
    try:
        nombre = _texto(_leer(request), "nombre", LONGITUD_MAXIMA)
        e = servicios.identificar(celular_de(request), nombre, ip_cliente(request))
    except PeticionInvalida:
        return _respuesta(_INVALIDA, 400)
    except servicios.ErrorDeChecada as error:
        return _error(error)
    reciente = e.reciente and {
        "tipo": e.reciente.tipo.value,
        "hora": hora_12(e.reciente.hora_local),
    }
    return _respuesta(
        {
            "ficha": e.ficha,
            "nombre": e.nombre,
            "empresa": e.empresa,
            "puesto": e.puesto,
            "siguiente": e.siguiente.value if e.siguiente else None,
            "reciente": reciente,
            "duda": e.duda
            and {"ficha": e.duda.ficha, "limite": e.duda.limite, "restantes": e.duda.restantes},
        }
    )


@require_POST
@sensitive_variables()
def checar(request: HttpRequest) -> JsonResponse:
    try:
        datos = _leer(request)
        ficha = _texto(datos, "ficha", 300)
        try:
            tipo = TipoChecada(_texto(datos, "tipo", 20))
            solicitud = uuid.UUID(_texto(datos, "id_solicitud", 36))
        except ValueError:
            raise PeticionInvalida from None
        lugar = datos.get("ubicacion")
        ubicacion = (
            servicios.leer_ubicacion(
                lugar.get("latitud"), lugar.get("longitud"), lugar.get("precision")
            )
            if isinstance(lugar, dict)
            else None
        )
        r = servicios.registrar_checada(celular_de(request), ficha, tipo, solicitud, ubicacion)
    except PeticionInvalida:
        return _respuesta(_INVALIDA, 400)
    except servicios.ErrorDeChecada as error:
        return _error(error)
    return _respuesta({"tipo": r.checada.tipo, "hora": hora_12(r.hora_local)})


@require_POST
@sensitive_variables()
def duda(request: HttpRequest) -> JsonResponse:
    try:
        datos = _leer(request)
        ficha = _texto(datos, "ficha", 300)
        texto = _texto(datos, "texto", _DUDA_CRUDA_MAXIMA)
        try:
            solicitud = uuid.UUID(_texto(datos, "id_solicitud", 36))
        except ValueError:
            raise PeticionInvalida from None
        dudas.enviar_duda(celular_de(request), ficha, texto, solicitud)
    except PeticionInvalida:
        return _respuesta(_INVALIDA, 400)
    except servicios.ErrorDeChecada as error:
        return _error(error)
    return _respuesta({"enviada": True})


app_name = "api"
urlpatterns = [
    path("identificar/", identificar, name="identificar"),
    path("checar/", checar, name="checar"),
    path("duda/", duda, name="duda"),
]
