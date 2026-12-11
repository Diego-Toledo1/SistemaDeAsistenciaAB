"""Importar empleados desde Excel en el panel (P-022, D-147, D-150).

Las reglas están en ``personal.importacion``. Aquí: descargar la plantilla,
subir el archivo (solo en memoria y con tope de tamaño), mostrar el análisis y
confirmar. Entre el análisis y la confirmación las filas viajan en el
formulario, firmadas con la llave del servidor, atadas al administrador y con
una hora de vencimiento: el servidor no guarda el archivo en ningún lado.
"""

from __future__ import annotations

import io
import uuid
from typing import Any

from django.contrib import messages
from django.core import signing
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.core.files.uploadhandler import FileUploadHandler, StopUpload
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from asistencia.comun.ip import ip_cliente
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.acciones import _autor
from asistencia.panel.views import _pagina
from asistencia.personal import importacion as imp

SECCION = "empleados"
VIGENCIA = 60 * 60  # segundos para confirmar después del análisis
# Lo que el navegador agrega alrededor del archivo (campos y separadores).
_MARGEN = 64 * 1024
MUY_GRANDE = "El archivo pesa más de 2 MB. Divide los empleados en varios archivos."
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class _SubidaEnMemoria(FileUploadHandler):
    """Todo en memoria y con tope total: nada del Excel se escribe en disco."""

    def __init__(self, request: HttpRequest | None = None) -> None:
        super().__init__(request)
        self.excedido = False
        self._total = 0
        self._buf = io.BytesIO()

    def new_file(self, *args: Any, **kwargs: Any) -> None:
        super().new_file(*args, **kwargs)
        self._buf = io.BytesIO()

    def receive_data_chunk(self, raw_data: bytes, start: int) -> None:
        self._total += len(raw_data)
        if self._total > imp.LIMITE_BYTES:
            self.excedido = True
            raise StopUpload(connection_reset=False)
        self._buf.write(raw_data)

    def file_complete(self, file_size: int) -> InMemoryUploadedFile:
        self._buf.seek(0)
        return InMemoryUploadedFile(
            self._buf,
            self.field_name,
            self.file_name or "",
            self.content_type,
            file_size,
            self.charset,
            self.content_type_extra,
        )


def _sal(request: HttpRequest) -> str:
    return f"panel.importar.{request.user.pk}"


@sensitive_variables()
def _firmar(request: HttpRequest, filas: list[imp.Fila], huella: str) -> str:
    datos = {"l": uuid.uuid4().hex, "h": huella, "f": [[n, list(v)] for n, v in filas]}
    return signing.dumps(datos, salt=_sal(request), compress=True)


def _mostrar(
    request: HttpRequest, *, error: str = "", analisis: imp.Analisis | None = None, **extra: Any
) -> HttpResponse:
    contexto: dict[str, Any] = {"error": error, "analisis": analisis, **extra}
    respuesta = _pagina(
        request,
        "panel/importar.html",
        SECCION,
        columnas=imp.COLUMNAS,
        limite=imp.LIMITE_FILAS,
        **contexto,
    )
    # Con nombres y teléfonos: que el navegador no guarde la página.
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@solo_administradores
@require_GET
def plantilla(request: HttpRequest) -> HttpResponse:
    respuesta = HttpResponse(imp.plantilla(), content_type=XLSX)
    respuesta["Content-Disposition"] = 'attachment; filename="plantilla-empleados.xlsx"'
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@csrf_exempt  # se revisa en _analizar, después de poner el manejador de la subida
@solo_administradores
@require_http_methods(["GET", "POST"])
def importar(request: HttpRequest) -> HttpResponse:
    if request.method == "GET":
        return _mostrar(request)
    try:
        largo = int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        largo = 0
    if largo > imp.LIMITE_BYTES + _MARGEN:
        # Ni se lee: un archivo enorme no llega a la memoria.
        return _mostrar(request, error=MUY_GRANDE)
    manejador = _SubidaEnMemoria(request)
    request.upload_handlers = [manejador]
    return _analizar(request, manejador)


@csrf_protect
@sensitive_variables()
def _analizar(request: HttpRequest, manejador: _SubidaEnMemoria) -> HttpResponse:
    archivo = request.FILES.get("archivo")
    if manejador.excedido:
        return _mostrar(request, error=MUY_GRANDE)
    if archivo is None:
        return _mostrar(request, error="Elige el archivo de Excel para revisarlo.")
    try:
        filas = imp.leer(archivo.read())
    except imp.ArchivoInvalido as ex:
        return _mostrar(request, error=str(ex))
    analisis = imp.analizar(filas)
    token = "" if analisis.con_errores else _firmar(request, filas, analisis.huella)
    return _mostrar(request, analisis=analisis, token=token)


@sensitive_post_parameters("datos")
@solo_administradores
@require_POST
@sensitive_variables()
def confirmar(request: HttpRequest) -> HttpResponse:
    try:
        datos = signing.loads(request.POST.get("datos", ""), salt=_sal(request), max_age=VIGENCIA)
        filas = imp.filas_validas(datos["f"])
        huella, lote = str(datos["h"]), str(datos["l"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return _mostrar(
            request,
            error="El análisis venció (dura una hora) o no es válido. Sube el archivo otra vez.",
        )
    try:
        n = imp.importar(filas, huella, lote, _autor(request), ip_cliente(request))
    except imp.YaImportado:
        messages.info(request, "Esa importación ya estaba guardada.")
        return redirect(reverse("panel:empleados"))
    except imp.AnalisisCambio as ex:
        a = ex.analisis
        token = "" if a.con_errores else _firmar(request, filas, a.huella)
        return _mostrar(
            request,
            analisis=a,
            token=token,
            cambio=True,
        )
    except imp.ImportacionFallida as ex:
        return _mostrar(request, error=str(ex))
    messages.success(
        request,
        f"Se registraron {n} {'persona' if n == 1 else 'personas'}. Para checar, cada quien"
        " escribe su nombre completo tal como quedó.",
    )
    return redirect(reverse("panel:empleados"))
