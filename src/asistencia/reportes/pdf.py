"""Reporte en PDF cifrado con AES-256 (parte 9c, D-144).

Todo pasa en memoria: reportlab arma el PDF en un ``BytesIO`` y pypdf lo cifra
con ``algorithm="AES-256"`` explícito (revisión 6; sin indicarlo podría quedar
un cifrado débil). Solo sale el cifrado.

Los textos van escapados: reportlab interpreta etiquetas en sus párrafos, y un
nombre con "<" no debe cambiar el documento.
"""

from __future__ import annotations

import io
import secrets
from typing import Any, Final
from xml.sax.saxutils import escape

from django.views.decorators.debug import sensitive_variables
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from asistencia.reportes import contenido as c
from asistencia.reportes.excel import datos_de_cabecera

_RESUMEN: Final = (
    ("Debía trabajar", "laborales"),
    ("Asistencias", "asistencias"),
    ("Faltas", "faltas"),
    ("Retardos", "retardos"),
    ("Salidas faltantes", "salidas_faltantes"),
    ("Comida", "comida"),
    ("Vacaciones", "vacaciones"),
    ("Sin calcular", "sin_calcular"),
)
_ESTILOS = getSampleStyleSheet()
_NORMAL = ParagraphStyle("n", parent=_ESTILOS["BodyText"], fontSize=8, leading=10)
_CHICO = ParagraphStyle("c", parent=_NORMAL, fontSize=7, leading=9, textColor=colors.grey)
_TITULO = ParagraphStyle("t", parent=_ESTILOS["Title"], fontSize=16, alignment=0)
_SUB = ParagraphStyle("s", parent=_ESTILOS["Heading3"], fontSize=10, spaceBefore=8)
_TABLA = TableStyle(
    [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E0E3E7")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#868D97")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]
)


def _p(texto: str, estilo: ParagraphStyle = _NORMAL) -> Paragraph:
    return Paragraph(escape(str(texto)), estilo)


def _tabla(filas: list[list[Any]], anchos: list[float] | None = None) -> Table:
    t = Table(
        [[x if isinstance(x, Paragraph) else _p(x) for x in fila] for fila in filas],
        colWidths=anchos,
        repeatRows=1,
    )
    t.setStyle(_TABLA)
    return t


def _resumen(primera: list[str], filas: list[tuple[list[Any], c.Resumen]]) -> Table:
    encabezado = [*primera, *(t for t, _ in _RESUMEN)]
    cuerpo = [[*ini, *(str(getattr(r, campo)) for _, campo in _RESUMEN)] for ini, r in filas]
    return _tabla([encabezado, *cuerpo])


def documento(reporte: c.Reporte, verificado: str) -> bytes:
    """El PDF sin cifrar, en memoria. No sale de este módulo sin cifrar."""
    salida = io.BytesIO()
    doc = SimpleDocTemplate(
        salida,
        pagesize=landscape(letter),
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Reporte de asistencia",
        author="",
        creator="",
        producer="",
    )
    partes: list[Any] = [
        _p(f"Reporte de asistencia {reporte.periodo.tipo.lower()}", _TITULO),
        _tabla(
            [
                ["Dato", "Valor"],
                *([k, v] for k, v in datos_de_cabecera(reporte, verificado).items()),
            ],
            [5 * cm, 19 * cm],
        ),
        Spacer(1, 6),
        _p("Resumen de todo el reporte", _SUB),
        _resumen(["Personas"], [([str(len(reporte.personas))], reporte.resumen)]),
    ]
    if reporte.anual:
        partes += [
            _p("Información general de los 12 meses", _SUB),
            _resumen(
                ["Mes", "Personas"],
                [
                    ([m.texto, "Sin días cerrados" if m.pendiente else str(m.personas)], m.resumen)
                    for m in reporte.meses
                ],
            ),
            _p("Detalle por persona y por mes", _SUB),
        ]
    for p in reporte.personas:
        encabezado = [_p(p.nombre, _SUB), _p(f"{p.tipo}. Ubicación: {p.puesto}.", _CHICO)]
        if reporte.anual:
            filas = [([m.texto], m.resumen) for m in p.meses]
            filas.append((["Total del año"], p.resumen))
            partes.append(KeepTogether([*encabezado, _resumen(["Mes"], filas)]))
            continue
        dias = [["Fecha", "Entrada", "Comida", "Salida", "Incidencias", "Observaciones"]]
        for d in p.dias:
            obs = list(d.observaciones)
            if d.ubicacion != p.puesto:
                obs.append(f"Ese día en: {d.ubicacion}.")
            incid = (
                ("Sí: " + ", ".join(d.incidencias))
                if d.incidencias
                else "Sí"
                if d.con_incidencias
                else "No"
            )
            dias.append([d.fecha_texto, d.entrada, d.comida, d.salida, incid, " ".join(obs)])
        resumen = _resumen([], [([], p.resumen)])
        partes += [
            *encabezado,
            _tabla(dias, [5.2 * cm, 2.6 * cm, 4.6 * cm, 2.6 * cm, 3.8 * cm, 6.8 * cm]),
            Spacer(1, 3),
            resumen,
        ]
    partes += [Spacer(1, 10), _p(c.NOTA_ZONA, _CHICO)]
    doc.build(partes)
    return salida.getvalue()


@sensitive_variables()
def cifrar(contenido: bytes, contrasena: str) -> bytes:
    """AES-256 del estándar PDF (revisión 6), en memoria.

    La contraseña de dueño es aleatoria y no se guarda: nadie cambia los
    permisos; con la mensual se abre y se imprime.
    """
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(contenido)))
    writer.encrypt(
        user_password=contrasena,
        owner_password=secrets.token_urlsafe(32),
        algorithm="AES-256",
    )
    salida = io.BytesIO()
    writer.write(salida)
    cifrado = salida.getvalue()
    # Comprobación al salir: cifrado y con AES-256 (revisión 6).
    if algoritmo(cifrado) != (5, 6, "/AESV3"):
        raise RuntimeError("El PDF no quedó cifrado con AES-256.")
    return cifrado


def algoritmo(pdf: bytes) -> tuple[int, int, str] | None:
    """(V, R, método) del diccionario /Encrypt; AES-256 es (5, 6, "/AESV3")."""
    lector = PdfReader(io.BytesIO(pdf))
    if not lector.is_encrypted:
        return None
    enc = lector.trailer["/Encrypt"].get_object()
    if not isinstance(enc, DictionaryObject):
        return None
    filtros = enc.get("/CF")
    metodo = ""
    if isinstance(filtros, DictionaryObject) and isinstance(
        std := filtros.get("/StdCF"), DictionaryObject
    ):
        metodo = str(std.get("/CFM", ""))
    # Los flujos y los textos deben usar ese filtro; "/Identity" los dejaría en claro.
    if str(enc.get("/StmF", "")) != "/StdCF" or str(enc.get("/StrF", "")) != "/StdCF":
        metodo = ""
    return int(enc.get("/V", 0)), int(enc.get("/R", 0)), metodo


@sensitive_variables()
def exportar(reporte: c.Reporte, verificado: str, contrasena: str) -> bytes:
    """El PDF cifrado, listo para enviar. Nada sin cifrar sale de aquí."""
    return cifrar(documento(reporte, verificado), contrasena)
