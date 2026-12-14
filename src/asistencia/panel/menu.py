"""Secciones del panel, en el orden del diseño aprobado (D-083).

Las que todavía no existen se muestran como "Próximamente", sin enlace.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Seccion:
    clave: str
    texto: str
    ruta: str | None  # nombre de la URL; None = todavía no existe
    nuevo_grupo: bool = False


MENU: tuple[Seccion, ...] = (
    Seccion("inicio", "Inicio", "panel:inicio"),
    Seccion("resumenes", "Resúmenes", "panel:resumenes"),
    Seccion("empleados", "Empleados", "panel:empleados"),
    Seccion("asistencia", "Asistencia", "panel:asistencia"),
    Seccion("incidencias", "Incidencias", "panel:incidencias"),
    Seccion("mensajes", "Mensajes", "panel:mensajes"),
    Seccion("manual", "Registro manual", "panel:manual"),
    Seccion("reportes", "Reportes", "panel:reportes", nuevo_grupo=True),
    Seccion("horarios", "Horarios", "panel:horarios", nuevo_grupo=True),
    Seccion("catalogos", "Catálogos", "panel:catalogos"),
    Seccion("celulares", "Celulares", "panel:celulares"),
    Seccion("reglas", "Reglas", "panel:reglas"),
    Seccion("bitacora", "Bitácora", "panel:bitacora", nuevo_grupo=True),
    Seccion("administradores", "Administradores", "panel:administradores"),
)
