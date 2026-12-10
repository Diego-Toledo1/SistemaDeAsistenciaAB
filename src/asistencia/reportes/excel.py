"""Reporte en Excel (.xlsx) cifrado con AES-256 (parte 9c, D-144).

Todo pasa en memoria: el libro se arma en un ``BytesIO``, se cifra en otro y
solo sale el cifrado. El archivo sin cifrar nunca toca el disco.

Los textos se escriben siempre como texto (nunca como fórmula), y los que
empiezan con ``=``, ``+``, ``-``, ``@`` llevan además el prefijo de comilla de
Excel, para que una celda no se pueda volver fórmula al editarla.
"""

from __future__ import annotations

import io
from typing import Any, Final

import msoffcrypto
import xlsxwriter
from django.views.decorators.debug import sensitive_variables
from msoffcrypto.format.ooxml import OOXMLFile

from asistencia.reportes import contenido as c

_PELIGROSOS: Final = ("=", "+", "-", "@", "\t", "\r")
_COLUMNAS_DIA: Final = (
    ("Persona", 32),
    ("Tipo", 14),
    ("Fecha", 30),
    ("Entrada", 16),
    ("Comida", 30),
    ("Salida", 16),
    ("Incidencias", 12),
    ("Cuáles", 30),
    ("Observaciones", 50),
    ("Ubicación", 50),
)
_COLUMNAS_RESUMEN: Final = (
    ("Días que debía trabajar", "laborales"),
    ("Asistencias", "asistencias"),
    ("Faltas", "faltas"),
    ("Retardos", "retardos"),
    ("Salidas faltantes", "salidas_faltantes"),
    ("Incidencias de comida", "comida"),
    ("Vacaciones", "vacaciones"),
    ("Sin calcular", "sin_calcular"),
)


class _Hoja:
    """Escribe siempre texto como texto y números como números."""

    def __init__(self, libro: Any, hoja: Any) -> None:
        self.hoja = hoja
        self.normal = libro.add_format({"text_wrap": True, "valign": "top"})
        self.comilla = libro.add_format({"text_wrap": True, "valign": "top", "quote_prefix": True})
        self.titulo = libro.add_format({"bold": True, "font_size": 14})
        self.negrita = libro.add_format({"bold": True, "text_wrap": True, "valign": "top"})
        self.encabezado = libro.add_format(
            {"bold": True, "bg_color": "#E0E3E7", "border": 1, "text_wrap": True, "valign": "top"}
        )
        self.fila = 0

    def texto(self, fila: int, col: int, valor: str, formato: Any = None) -> None:
        valor = str(valor)
        if formato is None:
            formato = self.comilla if valor.startswith(_PELIGROSOS) else self.normal
        self.hoja.write_string(fila, col, valor, formato)

    def renglon(self, valores: list[str | int], formato: Any = None) -> None:
        for col, v in enumerate(valores):
            if isinstance(v, int) and not isinstance(v, bool):
                self.hoja.write_number(self.fila, col, v, formato or self.normal)
            else:
                self.texto(self.fila, col, str(v), formato)
        self.fila += 1

    def salto(self, n: int = 1) -> None:
        self.fila += n


def _cabecera(h: _Hoja, reporte: c.Reporte, datos: dict[str, str]) -> None:
    h.texto(h.fila, 0, f"Reporte de asistencia {reporte.periodo.tipo.lower()}", h.titulo)
    h.salto()
    for etiqueta, valor in datos.items():
        h.texto(h.fila, 0, etiqueta, h.negrita)
        h.texto(h.fila, 1, valor)
        h.salto()
    h.salto()


def _resumen(h: _Hoja, primera: list[str], filas: list[tuple[list[str | int], c.Resumen]]) -> None:
    h.renglon([*primera, *(t for t, _ in _COLUMNAS_RESUMEN)], h.encabezado)
    for inicio, r in filas:
        h.renglon([*inicio, *(int(getattr(r, campo)) for _, campo in _COLUMNAS_RESUMEN)])


def datos_de_cabecera(reporte: c.Reporte, verificado: str) -> dict[str, str]:
    """Lo que va arriba de cada formato (Excel y PDF dicen lo mismo)."""
    datos = {
        "Empresa": reporte.empresa,
        reporte.alcance.nivel_texto: reporte.alcance.texto,
        "Periodo": c.periodo_texto(reporte.periodo),
    }
    if reporte.cubierto is not None and reporte.incompleto:
        datos["Días incluidos"] = (
            f"Del {c.fecha_completa(reporte.cubierto.desde).lower()}"
            f" al {c.fecha_completa(reporte.cubierto.hasta).lower()}"
        )
    datos["Generado"] = reporte.generado_texto
    datos["Verificado"] = verificado
    return datos


def libro(reporte: c.Reporte, verificado: str) -> bytes:
    """El .xlsx sin cifrar, en memoria. No sale de este módulo sin cifrar."""
    salida = io.BytesIO()
    wb = xlsxwriter.Workbook(
        salida,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    )
    wb.set_properties({"title": "Reporte de asistencia", "author": "", "company": ""})
    datos = datos_de_cabecera(reporte, verificado)

    # Hoja 1: resumen (y en el anual, los 12 meses).
    h = _Hoja(wb, wb.add_worksheet("Resumen"))
    h.hoja.set_column(0, 0, 28)
    h.hoja.set_column(1, 9, 16)
    _cabecera(h, reporte, datos)
    _resumen(h, ["Personas"], [([len(reporte.personas)], reporte.resumen)])
    if reporte.anual:
        h.salto()
        h.texto(h.fila, 0, "Información general de los 12 meses", h.negrita)
        h.salto()
        _resumen(
            h,
            ["Mes", "Personas"],
            [([m.texto, m.personas], m.resumen) for m in reporte.meses if not m.pendiente],
        )
        for m in reporte.meses:
            if m.pendiente:
                h.renglon([m.texto, "Todavía no tiene días cerrados"])
    h.salto()
    h.texto(h.fila, 0, c.NOTA_ZONA)

    # Hoja 2: el detalle (por día; en el anual, por persona y mes).
    if reporte.anual:
        d = _Hoja(wb, wb.add_worksheet("Por persona y mes"))
        d.hoja.set_column(0, 0, 32)
        d.hoja.set_column(1, 2, 18)
        d.hoja.set_column(3, 11, 14)
        filas: list[tuple[list[str | int], c.Resumen]] = []
        for p in reporte.personas:
            filas += [([p.nombre, p.tipo, m.texto], m.resumen) for m in p.meses]
            filas.append(([p.nombre, p.tipo, "Total del año"], p.resumen))
        _resumen(d, ["Persona", "Tipo", "Mes"], filas)
    else:
        d = _Hoja(wb, wb.add_worksheet("Detalle por día"))
        for col, (_, ancho) in enumerate(_COLUMNAS_DIA):
            d.hoja.set_column(col, col, ancho)
        d.renglon([t for t, _ in _COLUMNAS_DIA], d.encabezado)
        d.hoja.freeze_panes(1, 1)
        for p in reporte.personas:
            for dia in p.dias:
                observaciones = list(dia.observaciones)
                if dia.ubicacion != p.puesto:
                    observaciones.append(f"Ese día en: {dia.ubicacion}.")
                d.renglon(
                    [
                        p.nombre,
                        p.tipo,
                        dia.fecha_texto,
                        dia.entrada,
                        dia.comida,
                        dia.salida,
                        "Sí" if dia.con_incidencias else "No",
                        ", ".join(dia.incidencias),
                        " ".join(observaciones),
                        dia.ubicacion,
                    ]
                )
        # Resumen por persona, en su propia hoja.
        r = _Hoja(wb, wb.add_worksheet("Resumen por persona"))
        r.hoja.set_column(0, 0, 32)
        r.hoja.set_column(1, 1, 14)
        r.hoja.set_column(2, 2, 50)
        r.hoja.set_column(3, 10, 14)
        _resumen(
            r,
            ["Persona", "Tipo", "Ubicación"],
            [([p.nombre, p.tipo, p.puesto], p.resumen) for p in reporte.personas],
        )
    wb.close()
    return salida.getvalue()


@sensitive_variables()
def cifrar(contenido: bytes, contrasena: str) -> bytes:
    """Cifrado nativo de Office (ECMA-376 Agile, AES-256), en memoria.

    msoffcrypto-tool marca su cifrado como experimental: lo cubren pruebas que
    descifran y comparan, y que leen el algoritmo del encabezado (D-144).
    """
    entrada, salida = io.BytesIO(contenido), io.BytesIO()
    OOXMLFile(entrada).encrypt(contrasena, salida)
    cifrado = salida.getvalue()
    # Comprobación al salir (la librería es experimental): debe estar cifrado y,
    # descifrado en memoria con la misma contraseña, ser el mismo libro.
    archivo = msoffcrypto.OfficeFile(io.BytesIO(cifrado))
    if not archivo.is_encrypted():
        raise RuntimeError("El Excel no quedó cifrado.")
    archivo.load_key(password=contrasena)
    vuelta = io.BytesIO()
    archivo.decrypt(vuelta)
    if vuelta.getvalue() != contenido:
        raise RuntimeError("El Excel cifrado no abre igual que el original.")
    return cifrado


@sensitive_variables()
def exportar(reporte: c.Reporte, verificado: str, contrasena: str) -> bytes:
    """El Excel cifrado, listo para enviar. Nada sin cifrar sale de aquí."""
    return cifrar(libro(reporte, verificado), contrasena)
