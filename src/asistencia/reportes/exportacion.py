"""Exportar un reporte verificado a Excel o PDF cifrados (parte 9c, P-006).

Reglas que se comprueban aquí, en el servidor:

- Solo se exporta un reporte con su verificación confirmada (P-007), y solo si
  su contenido sigue siendo el que se verificó (misma huella). Si algo cambió
  después, hay que verificarlo otra vez.
- Se cifra con la contraseña del mes en que se exporta (D-143).
- Todo en memoria; nada sin cifrar se escribe en disco (D-144).
- La bitácora guarda qué se exportó, en qué formato y de qué mes es la
  contraseña, nunca la contraseña.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from django.contrib.auth.models import User
from django.utils.text import slugify
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.panel import presentacion as p
from asistencia.reportes import contenido as c
from asistencia.reportes import contrasenas, excel, pdf
from asistencia.reportes import verificacion as ver
from asistencia.reportes.models import VerificacionReporte


@dataclass(frozen=True, slots=True)
class Formato:
    nombre: str
    extension: str
    tipo: str  # tipo MIME
    generar: Callable[[c.Reporte, str, str], bytes]


FORMATOS: Final[dict[str, Formato]] = {
    "xlsx": Formato(
        "Excel",
        "xlsx",
        # Cifrado, el .xlsx es un contenedor OLE; se anuncia como lo que el usuario abre.
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        excel.exportar,
    ),
    "pdf": Formato("PDF", "pdf", "application/pdf", pdf.exportar),
}

NO_VERIFICADO = "Este reporte todavía no está verificado. Verifícalo antes de exportarlo."
CAMBIO = (
    "El reporte cambió después de verificarlo (se corrigió algo o cerró un día más)."
    " Verifícalo otra vez para exportarlo."
)
SIN_LUGAR = "El lugar de este reporte ya no existe."


class NoSePuedeExportar(Exception):
    """El mensaje se muestra tal cual."""


@dataclass(frozen=True, slots=True)
class Archivo:
    nombre: str
    tipo: str
    contenido: bytes  # ya cifrado


def mes_texto(ahora: datetime) -> str:
    año, mes = contrasenas.mes_de(ahora)
    return p.mes_texto(año, mes).lower()


def nombre_archivo(reporte: c.Reporte, extension: str) -> str:
    """Solo letras, números y guiones: sin datos personales ni la contraseña."""
    partes = [
        "reporte",
        reporte.periodo.tipo.lower(),
        slugify(reporte.empresa)[:40],
        slugify(reporte.alcance.texto)[:60],
        reporte.periodo.desde.isoformat(),
    ]
    return "-".join(x for x in partes if x) + f".{extension}"


@sensitive_variables()
def exportar(pk: Any, autor: User, formato: str, ahora: datetime, ip: str | None = None) -> Archivo:
    """El archivo cifrado de una verificación confirmada del administrador."""
    f = FORMATOS.get(formato)
    if f is None:
        raise NoSePuedeExportar("Ese formato no existe.")
    v = (
        VerificacionReporte.objects.select_related("empresa", "autor")
        .filter(pk=pk, autor=autor)
        .first()
    )
    if v is None:
        raise VerificacionReporte.DoesNotExist
    if v.confirmada_en is None:
        raise NoSePuedeExportar(NO_VERIFICADO)
    reporte = ver.reporte_de(v, ahora)
    if reporte is None:
        raise NoSePuedeExportar(SIN_LUGAR)
    if reporte.huella != v.huella or reporte.cubierto is None:
        raise NoSePuedeExportar(CAMBIO)
    año, mes = contrasenas.mes_de(ahora)
    try:
        contrasena = contrasenas.del_mes(año, mes)
    except contrasenas.SinLlave as ex:
        raise NoSePuedeExportar(str(ex)) from None
    verificado = f"{v.autor.get_username()}, {c.momento_texto(v.confirmada_en)}"
    contenido = f.generar(reporte, verificado, contrasena)
    del contrasena
    Bitacora.objects.create(
        actor=autor,
        accion="REPORTE_EXPORTADO",
        objeto_tipo="VerificacionReporte",
        objeto_id=str(v.pk),
        detalle={
            "formato": formato,
            "empresa": v.empresa_id,
            "nivel": v.nivel,
            "lugar": v.lugar_id,
            "periodo": v.periodo,
            "desde": reporte.cubierto.desde.isoformat(),
            "hasta": reporte.cubierto.hasta.isoformat(),
            "contrasena_mes": f"{año:04d}-{mes:02d}",  # de qué mes, nunca cuál
            "bytes": len(contenido),
        },
        ip=ip,
    )
    return Archivo(nombre_archivo(reporte, f.extension), f.tipo, contenido)


@sensitive_variables()
def mostrar_contrasena(autor: User, ahora: datetime, ip: str | None = None) -> str:
    """La contraseña del mes para un administrador; queda en la bitácora (sin ella)."""
    año, mes = contrasenas.mes_de(ahora)
    try:
        texto = contrasenas.del_mes(año, mes)
    except contrasenas.SinLlave as ex:
        raise NoSePuedeExportar(str(ex)) from None
    Bitacora.objects.create(
        actor=autor,
        accion="REPORTE_CONTRASENA_VISTA",
        objeto_tipo="ContrasenaMensual",
        detalle={"mes": f"{año:04d}-{mes:02d}"},
        ip=ip,
    )
    return texto
