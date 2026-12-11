"""Importar empleados desde Excel (P-022, D-147, D-150).

Tres pasos: descargar la plantilla, subir el Excel para que se analice (no se
guarda nada) y confirmar. Al confirmar se vuelve a analizar con candado: si algo
cambió desde el análisis (otro administrador dio de alta a alguien, se creó un
puesto) no se guarda nada y se muestra el análisis nuevo. Se guarda todo o nada.

- Las reglas de cada persona son las del alta de uno por uno (``revisar_alta``,
  nombre repetido); cada alta va a la bitácora como siempre, más un renglón de
  la importación.
- Zonas, ciudades, servicios, puestos y horarios que no existen se crean,
  avisando en el análisis (D-147). Las empresas no: deben existir.
- El archivo se lee en memoria y con topes (tamaño, partes del zip, tamaño
  descomprimido, filas); openpyxl usa defusedxml (XML malicioso). Nada del
  archivo se escribe en disco ni en los logs.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import warnings
import zipfile
from collections.abc import Sequence
from dataclasses import astuple, dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from django.contrib.auth.models import User
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos import servicios as cat
from asistencia.catalogos.models import (
    ZONAS_HORARIAS_MX,
    Ciudad,
    Empresa,
    Puesto,
    Servicio,
    Zona,
)
from asistencia.comun.texto import limpiar
from asistencia.dominio.identificacion import normalizar_nombre
from asistencia.personal import empleados as emp
from asistencia.personal import horarios as hor
from asistencia.personal.models import Genero, Horario, TipoEmpleado

logger = logging.getLogger(__name__)

LIMITE_BYTES = 2 * 1024 * 1024
LIMITE_FILAS = 1000
# Un xlsx de 2 MB normal se descomprime a unos cuantos MB; más es una bomba zip.
_LIMITE_DESCOMPRIMIDO = 40 * 1024 * 1024
_LIMITE_PARTES_ZIP = 300
# Renglones vacíos con formato que Excel a veces deja al final.
_RENGLONES_MAX = LIMITE_FILAS + 5000
_LARGO_CELDA = 500
HOJA = "Empleados"
ACCION = "EMPLEADOS_IMPORTADOS"

NO_ES_EXCEL = "No se pudo leer el archivo. Usa la plantilla y guárdala como Excel (.xlsx)."


@dataclass(frozen=True, slots=True)
class Columna:
    clave: str
    titulo: str
    tipo: str  # texto, fecha u hora
    obligatoria: bool
    ayuda: str


COLUMNAS: tuple[Columna, ...] = (
    Columna(
        "nombre",
        "Nombre completo",
        "texto",
        True,
        "Con apellidos, tal como lo escribirá en el celular para checar. Solo letras.",
    ),
    Columna("tipo", "Tipo", "texto", True, "Guardia o Limpieza."),
    Columna("empresa", "Empresa", "texto", True, "Una de las empresas registradas (lista)."),
    Columna("zona", "Zona", "texto", True, "Si no existe, se crea."),
    Columna("ciudad", "Ciudad", "texto", True, "Si no existe en esa zona, se crea."),
    Columna("servicio", "Servicio", "texto", True, "Si no existe en esa ciudad, se crea."),
    Columna("puesto", "Puesto", "texto", True, "Si no existe en ese servicio, se crea."),
    Columna(
        "zona_horaria",
        "Zona horaria del puesto",
        "texto",
        False,
        "Obligatoria si el puesto es nuevo (lista). Si ya existe, se puede dejar vacía.",
    ),
    Columna(
        "entrada",
        "Hora de entrada",
        "hora",
        False,
        "Como 07:00. Con la de salida se le asigna su horario; vacías, queda sin horario.",
    ),
    Columna("salida", "Hora de salida", "hora", False, "Como 15:00, el mismo día."),
    Columna(
        "fecha_alta",
        "Fecha de ingreso",
        "fecha",
        True,
        f"Día/mes/año. Primer día de trabajo; a lo más {emp.DIAS_ADELANTE_ALTA} días adelante.",
    ),
    Columna("telefono", "Teléfono", "texto", False, "10 dígitos, sin espacios."),
    Columna("nacimiento", "Fecha de nacimiento", "fecha", False, "Día/mes/año."),
    Columna("genero", "Género", "texto", True, "Mujer, Hombre o Sin especificar."),
)
_INDICE = {c.clave: i for i, c in enumerate(COLUMNAS)}
_TITULO = {c.clave: c.titulo for c in COLUMNAS}
# Campos del alta de uno por uno -> columna del Excel.
_CAMPO_COLUMNA = {
    "nombre_completo": "nombre",
    "tipo": "tipo",
    "genero": "genero",
    "telefono": "telefono",
    "fecha_nacimiento": "nacimiento",
    "fecha_alta": "fecha_alta",
}

# Número de renglón en Excel y los valores como texto, en el orden de COLUMNAS.
Fila = tuple[int, tuple[str, ...]]


class ArchivoInvalido(Exception):
    """El archivo no se pudo leer; el mensaje se puede mostrar."""


class AnalisisCambio(Exception):
    """Algo cambió desde el análisis: no se guardó nada (``analisis`` es el nuevo)."""

    def __init__(self, analisis: Analisis) -> None:
        super().__init__()
        self.analisis = analisis


class YaImportado(Exception):
    """Doble envío: esta importación ya se había guardado."""


class ImportacionFallida(Exception):
    """No se guardó nada; el mensaje dice en qué fila."""


def _clave(texto: str) -> str:
    return hor.clave_nombre(limpiar(texto))


_TIPOS = {_clave(x): v for v, et in TipoEmpleado.choices for x in (v, str(et))}
_GENEROS = {_clave(x): v for v, et in Genero.choices for x in (v, str(et))}
_ZONAS_HORARIAS = {_clave(x): v for v, et in ZONAS_HORARIAS_MX for x in (v, et)}


# --- Lectura del archivo -------------------------------------------------------------


def _hhmm(minutos: int) -> str:
    minutos = max(0, min(minutos, 24 * 60 - 1))
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _texto(valor: Any, tipo: str) -> str:
    """Una celda como texto, sin importar cómo la guardó Excel."""
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        if tipo == "hora":
            return _hhmm(valor.hour * 60 + valor.minute)
        if tipo == "fecha" or valor.time() == time():
            return valor.date().isoformat()
        return valor.isoformat(sep=" ")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, time):
        return _hhmm(valor.hour * 60 + valor.minute)
    if isinstance(valor, timedelta) and tipo == "hora":
        return _hhmm(round(valor.total_seconds() / 60))
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, int | float) and tipo == "hora" and 0 <= valor < 1:
        return _hhmm(round(valor * 24 * 60))  # fracción del día, sin formato de hora
    if isinstance(valor, int | float) and tipo == "fecha":
        # Un número suelto (1960) no es fecha: Excel lo leería como un día de 1905.
        return f"{valor:g}"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))  # teléfono escrito como número
    return limpiar(str(valor))[:_LARGO_CELDA]


def _columnas(encabezado: Sequence[Any] | None) -> list[int]:
    """Posición de cada columna de la plantilla según los títulos de la fila 1."""
    titulos = [_clave(str(v).rstrip("* ")) if v is not None else "" for v in encabezado or ()]
    if not any(titulos):
        raise ArchivoInvalido(
            "La fila 1 debe tener los títulos de la plantilla. Descarga la plantilla y"
            " copia ahí los datos."
        )
    esperados = {_clave(c.titulo): c for c in COLUMNAS}
    extra = [str(encabezado[i]) for i, t in enumerate(titulos) if t and t not in esperados]  # type: ignore[index]
    if extra:
        raise ArchivoInvalido(
            f"La columna «{extra[0][:60]}» no es de la plantilla. Usa la plantilla sin"
            " agregar ni cambiar columnas."
        )
    faltan = [c.titulo for c in COLUMNAS if _clave(c.titulo) not in titulos]
    if faltan:
        raise ArchivoInvalido(f"Falta la columna «{faltan[0]}». Usa la plantilla.")
    if len(set(t for t in titulos if t)) != len([t for t in titulos if t]):
        raise ArchivoInvalido("Hay columnas repetidas. Usa la plantilla.")
    return [titulos.index(_clave(c.titulo)) for c in COLUMNAS]


def _revisar_zip(contenido: bytes) -> None:
    if not contenido.startswith(b"PK\x03\x04"):
        raise ArchivoInvalido(NO_ES_EXCEL)
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            partes = z.infolist()
    except (zipfile.BadZipFile, ValueError, OSError):
        raise ArchivoInvalido(NO_ES_EXCEL) from None
    if len(partes) > _LIMITE_PARTES_ZIP or sum(p.file_size for p in partes) > _LIMITE_DESCOMPRIMIDO:
        raise ArchivoInvalido("El archivo es demasiado grande por dentro. Usa la plantilla.")
    if any(p.filename.lower().endswith("vbaproject.bin") for p in partes):
        raise ArchivoInvalido("El archivo trae macros. Guárdalo como Excel (.xlsx) sin macros.")


@sensitive_variables()
def leer(contenido: bytes) -> list[Fila]:
    """Filas con datos del Excel (hoja «Empleados», o la primera)."""
    if len(contenido) > LIMITE_BYTES:
        raise ArchivoInvalido("El archivo pesa más de 2 MB. Divide los empleados en varios.")
    _revisar_zip(contenido)
    import openpyxl
    from openpyxl.xml import DEFUSEDXML

    if not DEFUSEDXML:  # sin defusedxml, un XML malicioso podría agotar la memoria
        raise RuntimeError("openpyxl debe usar defusedxml para leer archivos subidos.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # avisos de extensiones de Excel no soportadas
            libro = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as ex:  # cualquier falla de un archivo dañado o que no es Excel
        # Solo el tipo: el mensaje podría traer contenido del archivo.
        logger.warning("Importación: no se pudo abrir un archivo (%s).", type(ex).__name__)
        raise ArchivoInvalido(NO_ES_EXCEL) from None
    filas: list[Fila] = []
    try:
        hoja = libro[HOJA] if HOJA in libro.sheetnames else libro.worksheets[0]
        # La medida que declara el archivo puede ser falsa o vieja: se lee todo.
        hoja.reset_dimensions()
        renglones = hoja.iter_rows(values_only=True)
        indices = _columnas(next(renglones, None))
        for numero, valores in enumerate(renglones, start=2):
            if numero > _RENGLONES_MAX:
                raise ArchivoInvalido(
                    f"El archivo tiene demasiados renglones. Importa a lo más {LIMITE_FILAS}"
                    " empleados a la vez."
                )
            textos = tuple(
                _texto(valores[i] if i < len(valores) else None, c.tipo)
                for i, c in zip(indices, COLUMNAS, strict=True)
            )
            if not any(textos):
                continue
            filas.append((numero, textos))
            if len(filas) > LIMITE_FILAS:
                raise ArchivoInvalido(
                    f"Son más de {LIMITE_FILAS} empleados. Divídelos en varios archivos."
                )
    except ArchivoInvalido:
        raise
    except Exception as ex:
        logger.warning("Importación: no se pudo leer un archivo (%s).", type(ex).__name__)
        raise ArchivoInvalido(NO_ES_EXCEL) from None
    finally:
        libro.close()
    if not filas:
        raise ArchivoInvalido("El archivo no trae empleados: llena la hoja desde la fila 2.")
    return filas


def filas_validas(datos: Any) -> list[Fila]:
    """Las filas tal como vuelven del formulario firmado (se revisa la forma)."""
    if not isinstance(datos, list) or not 0 < len(datos) <= LIMITE_FILAS:
        raise ValueError("filas")
    filas: list[Fila] = []
    for f in datos:
        numero, valores = f
        if not isinstance(numero, int) or not isinstance(valores, list):
            raise ValueError("fila")
        if len(valores) != len(COLUMNAS) or not all(isinstance(v, str) for v in valores):
            raise ValueError("valores")
        filas.append((numero, tuple(valores)))
    return filas


# --- Análisis ------------------------------------------------------------------------


@dataclass(slots=True, eq=False)
class Lugar:
    nivel: str  # zona, ciudad, servicio o puesto
    nombre: str
    padre: Lugar | None
    pk: int | None  # None: se va a crear
    clave: tuple[str, ...]
    zona_horaria: str = ""

    @property
    def ruta(self) -> str:
        partes: list[str] = []
        lugar: Lugar | None = self
        while lugar is not None:
            partes.append(lugar.nombre)
            lugar = lugar.padre
        return " / ".join(partes)

    @property
    def zona_horaria_texto(self) -> str:
        return dict(ZONAS_HORARIAS_MX).get(self.zona_horaria, "")

    @property
    def singular(self) -> str:
        return cat.NIVELES[self.nivel].singular


@dataclass(slots=True, eq=False)
class HorarioPlan:
    pk: int | None  # None: se va a crear
    nombre: str
    entrada: time
    duracion: int

    @property
    def salida(self) -> time:
        minutos = self.entrada.hour * 60 + self.entrada.minute + self.duracion
        return time(minutos // 60, minutos % 60)

    @property
    def texto(self) -> str:
        return f"{self.entrada:%H:%M} a {self.salida:%H:%M}"


@dataclass(slots=True)
class FilaAnalizada:
    numero: int
    nombre: str
    errores: list[tuple[str, str]] = field(default_factory=list)  # (columna, mensaje)
    avisos: list[str] = field(default_factory=list)
    persona: emp.DatosPersona | None = None
    empresa: Empresa | None = None
    puesto: Lugar | None = None
    horario: HorarioPlan | None = None
    fecha_alta: date | None = None

    def error(self, columna: str, mensaje: str) -> None:
        self.errores.append((_TITULO[columna], mensaje))


@dataclass(slots=True)
class Analisis:
    filas: list[FilaAnalizada]
    lugares_nuevos: list[Lugar]
    horarios_nuevos: list[HorarioPlan]
    huella: str = ""

    @property
    def con_errores(self) -> list[FilaAnalizada]:
        return [f for f in self.filas if f.errores]

    @property
    def listas(self) -> list[FilaAnalizada]:
        return [f for f in self.filas if not f.errores]


def _fecha(texto: str) -> date | None:
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto, re.ASCII)
    if m:
        a, me, d = (int(x) for x in m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", texto, re.ASCII):
        d, me, a = (int(x) for x in m.groups())
    else:
        return None
    try:
        return date(a, me, d)
    except ValueError:
        return None


def _hora(texto: str) -> time | None:
    t = texto.lower().replace(" ", "").replace(".", "")
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?(am|pm|hrs|h)?", t, re.ASCII)
    if not m:
        return None
    h, mi, sufijo = int(m.group(1)), int(m.group(2)), m.group(3)
    if sufijo in ("am", "pm"):
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if sufijo == "pm" else 0)
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    return time(h, mi)


_NIVELES_LUGAR = ("zona", "ciudad", "servicio", "puesto")
_FECHA_MAL = "Escribe la fecha como día/mes/año, por ejemplo 15/01/2026."


class _Analizador:
    def __init__(self) -> None:
        self.empresas = {cat.clave_nombre(e.nombre): e for e in Empresa.objects.all()}
        self.existentes: dict[str, dict[tuple[int | None, str], Any]] = {
            "zona": {(None, cat.clave_nombre(z.nombre)): z for z in Zona.objects.all()},
            "ciudad": {(c.zona_id, cat.clave_nombre(c.nombre)): c for c in Ciudad.objects.all()},
            "servicio": {
                (s.ciudad_id, cat.clave_nombre(s.nombre)): s for s in Servicio.objects.all()
            },
            "puesto": {
                (p.servicio_id, cat.clave_nombre(p.nombre)): p for p in Puesto.objects.all()
            },
        }
        self.horarios_existentes = list(Horario.objects.order_by("nombre"))
        self.activos = set(emp.activos_desde_hoy().values_list("nombre_normalizado", flat=True))
        self.lugares: dict[tuple[str, ...], Lugar] = {}
        self.lugares_nuevos: list[Lugar] = []
        self.horarios: dict[tuple[time, int], HorarioPlan] = {}
        self.horarios_nuevos: list[HorarioPlan] = []
        self.nombres: dict[str, int] = {}
        self.zona_de_fila: dict[tuple[str, ...], int] = {}

    def lugar(self, f: FilaAnalizada, nivel: str, texto: str, padre: Lugar | None) -> Lugar | None:
        n = cat.NIVELES[nivel]
        try:
            nombre = cat.revisar_nombre(n, texto)
        except cat.CatalogoInvalido as ex:
            f.error(nivel, str(ex))
            return None
        clave = (padre.clave if padre else ()) + (cat.clave_nombre(nombre),)
        if clave in self.lugares:
            return self.lugares[clave]
        existente = None
        if padre is None or padre.pk is not None:
            existente = self.existentes[nivel].get((padre.pk if padre else None, clave[-1]))
        if existente is not None:
            if not cat.activo(existente, n):
                f.error(
                    nivel,
                    f"{n.singular.capitalize()} «{existente.nombre}» está inactiv"
                    f"{'a' if n.femenino else 'o'}: reactívalo en Catálogos o corrige el"
                    " nombre.",
                )
                return None
            lugar = Lugar(
                nivel,
                existente.nombre,
                padre,
                existente.pk,
                clave,
                getattr(existente, "zona_horaria", ""),
            )
        else:
            lugar = Lugar(nivel, nombre, padre, None, clave)
            self.lugares_nuevos.append(lugar)
        self.lugares[clave] = lugar
        return lugar

    def puesto(self, f: FilaAnalizada, v: dict[str, str]) -> None:
        padre: Lugar | None = None
        for nivel in _NIVELES_LUGAR:
            if not v[nivel]:
                f.error(nivel, "Falta este dato.")
                return
            padre = self.lugar(f, nivel, v[nivel], padre)
            if padre is None:
                return
        if padre is None:  # no pasa: el ciclo de arriba siempre deja el puesto
            return
        zona = ""
        if v["zona_horaria"]:
            zona = _ZONAS_HORARIAS.get(_clave(v["zona_horaria"]), "")
            if not zona:
                f.error("zona_horaria", "Elige una zona horaria de la lista de la plantilla.")
                return
        if padre.pk is not None:
            if zona and zona != padre.zona_horaria:
                f.error(
                    "zona_horaria",
                    f"El puesto ya existe con la zona «{padre.zona_horaria_texto}»: deja la"
                    " columna vacía o corrígela.",
                )
                return
        elif not padre.zona_horaria:
            if not zona:
                f.error("zona_horaria", "El puesto es nuevo: elige su zona horaria.")
                return
            padre.zona_horaria = zona
            self.zona_de_fila[padre.clave] = f.numero
        elif zona and zona != padre.zona_horaria:
            f.error(
                "zona_horaria",
                f"La fila {self.zona_de_fila[padre.clave]} le puso otra zona horaria a este"
                " puesto nuevo.",
            )
            return
        f.puesto = padre

    def horario(self, f: FilaAnalizada, v: dict[str, str]) -> None:
        if not v["entrada"] and not v["salida"]:
            f.avisos.append("Sin horario: sus días saldrán como «No se pudo calcular».")
            return
        entrada, salida = _hora(v["entrada"]), _hora(v["salida"])
        for columna, valor, hora in (
            ("entrada", v["entrada"], entrada),
            ("salida", v["salida"], salida),
        ):
            if not valor:
                f.error(columna, "Escribe las dos horas, o deja las dos vacías.")
            elif hora is None:
                f.error(columna, "Escribe la hora como 07:00 o 15:30.")
        if entrada is None or salida is None:
            return
        nombre = f"{entrada:%H:%M} a {salida:%H:%M}"
        try:
            _, entrada, duracion = hor.revisar(hor.DatosHorario(nombre, entrada, salida))
        except emp.DatosInvalidos as ex:
            for campo, mensaje in ex.errores.items():
                f.error("salida" if campo == "salida" else "entrada", mensaje)
            return
        llave = (entrada, duracion)
        if llave not in self.horarios:
            igual = next(
                (
                    h
                    for h in self.horarios_existentes
                    if h.activo and (h.hora_entrada, h.duracion_min) == llave
                ),
                None,
            )
            inactivo = next(
                (
                    h
                    for h in self.horarios_existentes
                    if not h.activo and (h.hora_entrada, h.duracion_min) == llave
                ),
                None,
            )
            if igual is not None:
                self.horarios[llave] = HorarioPlan(igual.pk, igual.nombre, entrada, duracion)
            elif inactivo is not None:
                # Lo inactivo no se reutiliza ni se duplica: se reactiva a propósito.
                f.error(
                    "entrada",
                    f"El horario «{inactivo.nombre}» tiene esas horas y está inactivo:"
                    " reactívalo en Horarios.",
                )
                return
            else:
                mismo_nombre = next(
                    (
                        h
                        for h in self.horarios_existentes
                        if hor.clave_nombre(h.nombre) == hor.clave_nombre(nombre)
                    ),
                    None,
                )
                if mismo_nombre is not None:
                    que = "está inactivo" if not mismo_nombre.activo else "tiene otras horas"
                    f.error(
                        "entrada",
                        f"El horario «{mismo_nombre.nombre}» {que}: reactívalo o ajústalo en"
                        " Horarios.",
                    )
                    return
                plan = HorarioPlan(None, nombre, entrada, duracion)
                self.horarios[llave] = plan
                self.horarios_nuevos.append(plan)
        f.horario = self.horarios[llave]

    @sensitive_variables()
    def persona(self, f: FilaAnalizada, v: dict[str, str]) -> None:
        for clave in ("nombre", "tipo", "fecha_alta", "genero", "empresa"):
            if not v[clave]:
                f.error(clave, "Falta este dato.")
        tipo = _TIPOS.get(_clave(v["tipo"]), "")
        if v["tipo"] and not tipo:
            f.error("tipo", "Escribe Guardia o Limpieza.")
        genero = _GENEROS.get(_clave(v["genero"]), "")
        if v["genero"] and not genero:
            f.error("genero", "Escribe Mujer, Hombre o Sin especificar.")
        fecha_alta = _fecha(v["fecha_alta"]) if v["fecha_alta"] else None
        if v["fecha_alta"] and fecha_alta is None:
            f.error("fecha_alta", _FECHA_MAL)
        nacimiento = _fecha(v["nacimiento"]) if v["nacimiento"] else None
        if v["nacimiento"] and nacimiento is None:
            f.error("nacimiento", _FECHA_MAL)
        if v["empresa"]:
            empresa = self.empresas.get(cat.clave_nombre(limpiar(v["empresa"])))
            if empresa is None:
                f.error("empresa", "No existe esa empresa: usa una de la lista de la plantilla.")
            elif not empresa.activa:
                f.error("empresa", f"La empresa «{empresa.nombre}» está inactiva.")
            else:
                f.empresa = empresa
        datos = emp.DatosPersona(v["nombre"], tipo, v["telefono"], nacimiento, genero)
        # Sin fecha de ingreso válida se revisa lo demás contra la más lejana posible.
        limpia, errores = emp.revisar_alta(datos, fecha_alta or date.max)
        ya = {c for c, _ in f.errores}
        for campo, mensaje in errores.items():
            columna = _CAMPO_COLUMNA.get(campo)
            if columna is None or _TITULO[columna] in ya:
                continue
            if campo == "fecha_alta" and fecha_alta is None:
                continue
            f.error(columna, mensaje)
        if limpia is None or fecha_alta is None:
            return
        normal = normalizar_nombre(limpia.nombre_completo)
        if normal in self.nombres:
            f.error("nombre", f"El mismo nombre ya está en la fila {self.nombres[normal]}.")
            return
        self.nombres[normal] = f.numero
        if normal in self.activos:
            f.error(
                "nombre",
                "Ya hay una persona activa con ese nombre completo. Revisa si ya estaba"
                " registrada.",
            )
            return
        f.persona, f.fecha_alta = limpia, fecha_alta


def _huella(a: Analisis) -> str:
    def lugar(lu: Lugar | None) -> Any:
        return None if lu is None else [lu.pk, list(lu.clave), lu.zona_horaria]

    def horario(h: HorarioPlan | None) -> Any:
        return None if h is None else [h.pk, h.nombre, h.entrada.isoformat(), h.duracion]

    datos = {
        "filas": [
            [
                f.numero,
                [list(f.errores), f.avisos],
                None if f.persona is None else list(astuple(f.persona)),
                f.empresa.pk if f.empresa else None,
                lugar(f.puesto),
                horario(f.horario),
                f.fecha_alta.isoformat() if f.fecha_alta else None,
            ]
            for f in a.filas
        ],
        "lugares": [
            [lu.nivel, lu.nombre, list(lu.clave), lu.zona_horaria] for lu in a.lugares_nuevos
        ],
        "horarios": [horario(h) for h in a.horarios_nuevos],
    }
    crudo = json.dumps(datos, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(crudo.encode()).hexdigest()


@sensitive_variables()
def analizar(filas: Sequence[Fila]) -> Analisis:
    """Qué se registraría y qué está mal, renglón por renglón. No guarda nada."""
    an = _Analizador()
    resultado: list[FilaAnalizada] = []
    for numero, valores in filas:
        v = {c.clave: valores[i] for i, c in enumerate(COLUMNAS)}
        f = FilaAnalizada(numero, v["nombre"])
        an.persona(f, v)
        an.puesto(f, v)
        an.horario(f, v)
        resultado.append(f)
    a = Analisis(resultado, an.lugares_nuevos, an.horarios_nuevos)
    a.huella = _huella(a)
    return a


# --- Registrar -------------------------------------------------------------------------


@sensitive_variables()
@transaction.atomic
def importar(
    filas: Sequence[Fila], huella: str, lote: str, actor: User, ip: str | None = None
) -> int:
    """Registra todo lo analizado o nada. Devuelve cuántas personas se dieron de alta."""
    # Mismo orden de candados siempre: catálogos, horarios, personal, filas de horario.
    cat._candado()
    hor._candado()
    if Bitacora.objects.filter(accion=ACCION, objeto_tipo="Importacion", objeto_id=lote).exists():
        raise YaImportado
    a = analizar(filas)
    if a.con_errores or a.huella != huella:
        raise AnalisisCambio(a)
    # Personal antes que las filas de horario, como el alta y "asignar horario".
    emp._candado()
    usados = {f.horario.pk for f in a.filas if f.horario is not None and f.horario.pk}
    list(Horario.objects.select_for_update().filter(pk__in=usados))
    creados: dict[tuple[str, ...], int] = {}
    numero = 0
    try:
        for lu in a.lugares_nuevos:
            padre_id = None
            if lu.padre is not None:
                padre_id = lu.padre.pk if lu.padre.pk is not None else creados[lu.padre.clave]
            obj = cat.crear(cat.NIVELES[lu.nivel], padre_id, lu.nombre, lu.zona_horaria, actor, ip)
            creados[lu.clave] = obj.pk
        horarios: dict[int, int] = {}
        for h in a.horarios_nuevos:
            nuevo = hor.crear(hor.DatosHorario(h.nombre, h.entrada, h.salida), actor, ip)
            horarios[id(h)] = nuevo.pk
        for f in a.filas:
            numero = f.numero
            if not (f.persona and f.empresa and f.puesto and f.fecha_alta):
                raise ImportacionFallida(f"Fila {f.numero}: faltan datos. No se guardó nada.")
            horario_id = None
            if f.horario is not None:
                horario_id = f.horario.pk or horarios[id(f.horario)]
            emp.dar_de_alta(
                emp.DatosAlta(
                    persona=f.persona,
                    empresa_id=f.empresa.pk,
                    puesto_id=f.puesto.pk or creados[f.puesto.clave],
                    horario_id=horario_id,
                    fecha_alta=f.fecha_alta,
                ),
                actor,
                ip,
            )
    except (
        emp.DatosInvalidos,
        emp.YaGuardado,
        cat.CatalogoInvalido,
        cat.YaGuardado,
        hor.HorarioYaGuardado,
    ) as ex:
        donde = f"Fila {numero}: " if numero else ""
        raise ImportacionFallida(
            f"{donde}{ex if str(ex) else 'no se pudo registrar'}. No se guardó nada."
        ) from None
    Bitacora.objects.create(
        actor=actor,
        accion=ACCION,
        objeto_tipo="Importacion",
        objeto_id=lote,
        detalle={
            "empleados": len(a.filas),
            "lugares": len(a.lugares_nuevos),
            "horarios": len(a.horarios_nuevos),
        },
        ip=ip,
    )
    return len(a.filas)


# --- Plantilla -------------------------------------------------------------------------


def _lugares_activos() -> list[tuple[str, str, str, str, str]]:
    zonas = dict(ZONAS_HORARIAS_MX)
    puestos = Puesto.objects.filter(
        activo=True,
        servicio__activo=True,
        servicio__ciudad__activa=True,
        servicio__ciudad__zona__activa=True,
    ).select_related("servicio__ciudad__zona")
    return sorted(
        (
            p.servicio.ciudad.zona.nombre,
            p.servicio.ciudad.nombre,
            p.servicio.nombre,
            p.nombre,
            zonas.get(p.zona_horaria, p.zona_horaria),
        )
        for p in puestos
    )


def plantilla() -> bytes:
    """El Excel vacío para llenar: títulos, listas para elegir e instrucciones.

    Trae solo catálogos (empresas, lugares y zonas horarias), ningún dato de personas.
    """
    import xlsxwriter

    salida = io.BytesIO()
    libro = xlsxwriter.Workbook(salida, {"in_memory": True, "strings_to_formulas": False})
    titulo = libro.add_format(
        {"bold": True, "bg_color": "#DCE6F0", "border": 1, "text_wrap": True, "valign": "top"}
    )
    obligatorio = libro.add_format(
        {"bold": True, "bg_color": "#F7E3B5", "border": 1, "text_wrap": True, "valign": "top"}
    )
    formatos = {
        "texto": libro.add_format({"num_format": "@"}),
        "fecha": libro.add_format({"num_format": "dd/mm/yyyy"}),
        "hora": libro.add_format({"num_format": "hh:mm"}),
    }
    negritas = libro.add_format({"bold": True})
    ajuste = libro.add_format({"text_wrap": True, "valign": "top"})

    hoja = libro.add_worksheet(HOJA)
    listas = libro.add_worksheet("Listas")
    ultima = LIMITE_FILAS  # renglones 2 a LIMITE_FILAS + 1 (índice 1 a LIMITE_FILAS)
    for i, c in enumerate(COLUMNAS):
        hoja.write_string(
            0,
            i,
            c.titulo + (" *" if c.obligatoria else ""),
            obligatorio if c.obligatoria else titulo,
        )
        ancho = 34 if c.clave in ("nombre", "zona_horaria") else 18
        hoja.set_column(i, i, ancho, formatos[c.tipo])
        hoja.write_comment(0, i, c.ayuda)
    hoja.set_row(0, 32)
    hoja.freeze_panes(1, 0)

    def lista(
        columna_listas: int, encabezado: str, valores: list[str], clave: str, aviso: str
    ) -> None:
        listas.write_string(0, columna_listas, encabezado, negritas)
        for r, valor in enumerate(valores, start=1):
            listas.write_string(r, columna_listas, valor)
        if not valores:
            return
        letra = "ABCDEFGH"[columna_listas]
        col = _INDICE[clave]
        hoja.data_validation(
            1,
            col,
            ultima,
            col,
            {
                "validate": "list",
                "source": f"=Listas!${letra}$2:${letra}${len(valores) + 1}",
                "error_title": "Valor no válido",
                "error_message": aviso,
            },
        )

    lista(
        0, "Tipo", [str(et) for _, et in TipoEmpleado.choices], "tipo", "Elige Guardia o Limpieza."
    )
    lista(
        1,
        "Género",
        [str(et) for _, et in Genero.choices],
        "genero",
        "Elige una opción de la lista.",
    )
    lista(
        2,
        "Zona horaria",
        [et for _, et in ZONAS_HORARIAS_MX],
        "zona_horaria",
        "Elige una zona horaria de la lista.",
    )
    lista(
        3,
        "Empresa",
        [e.nombre for e in Empresa.objects.filter(activa=True).order_by("nombre")],
        "empresa",
        "Elige una empresa de la lista.",
    )
    listas.set_column(0, 3, 34)
    listas.protect()

    lugares = libro.add_worksheet("Lugares")
    encabezados = ("Zona", "Ciudad", "Servicio", "Puesto", "Zona horaria")
    for i, t in enumerate(encabezados):
        lugares.write_string(0, i, t, titulo)
    for r, renglon in enumerate(_lugares_activos(), start=1):
        for i, valor in enumerate(renglon):
            lugares.write_string(r, i, valor)
    lugares.set_column(0, 4, 28)
    lugares.freeze_panes(1, 0)

    ayuda = libro.add_worksheet("Instrucciones")
    ayuda.set_column(0, 0, 28)
    ayuda.set_column(1, 1, 90, ajuste)
    textos = [
        "Llena la hoja «Empleados», una persona por renglón, desde la fila 2. No cambies"
        " ni agregues columnas.",
        "Las columnas con * son obligatorias. Donde hay lista, elige de ella.",
        "Copia los nombres de zona, ciudad, servicio y puesto de la hoja «Lugares» para"
        " usar los que ya existen. Si escribes uno nuevo, el sistema lo crea y te avisa"
        " antes de guardar.",
        "Si pones hora de entrada y de salida, se usa un horario con esas horas; si no"
        " existe, se crea y te avisa.",
        f"A lo más {LIMITE_FILAS} personas y 2 MB por archivo.",
        "Al subirlo, el sistema revisa todo y te dice qué va a registrar y qué falta"
        " corregir. No guarda nada hasta que confirmes.",
    ]
    ayuda.write_string(0, 0, "Cómo llenar la plantilla", negritas)
    for r, t in enumerate(textos, start=1):
        ayuda.write_string(r, 1, t)
    r = len(textos) + 2
    ayuda.write_string(r, 0, "Columna", titulo)
    ayuda.write_string(r, 1, "Qué escribir", titulo)
    for i, c in enumerate(COLUMNAS, start=r + 1):
        ayuda.write_string(i, 0, c.titulo + (" *" if c.obligatoria else ""))
        ayuda.write_string(i, 1, c.ayuda)

    hoja.activate()
    libro.close()
    return salida.getvalue()
