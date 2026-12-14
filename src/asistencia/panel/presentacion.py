"""Cómo se muestra el cálculo del día en el panel: textos, colores y la barra de jornada.

Sin base de datos ni HTTP: todo se prueba con datos en memoria. El color
solo habla de asistencia (D-069); siempre va acompañado de texto.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from asistencia.dominio.evaluacion import (
    AccionFalta,
    AjusteFalta,
    EstadoMomento,
    Horario,
    Incidencia,
    ResultadoDia,
    SituacionDia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.tiempo import a_local

# Valor del filtro para los días que no se pudieron calcular (sin horario, sin reglas).
ERROR = "ERROR"

ESTADOS: dict[str, tuple[str, str]] = {
    # valor: (texto, color)
    EstadoMomento.PRESENTE: ("Presente", "presente"),
    EstadoMomento.EN_COMIDA: ("En comida", "comida"),
    EstadoMomento.TERMINO: ("Terminó", "termino"),
    EstadoMomento.POR_LLEGAR: ("Por llegar", "espera"),
    EstadoMomento.SIN_ENTRADA: ("Sin entrada", "sin"),
    EstadoMomento.VACACIONES: ("Vacaciones", "vac"),
    EstadoMomento.DESCANSO: ("Descanso", "linea"),
    EstadoMomento.FALTA: ("Falta", "sin"),
    EstadoMomento.FALTA_QUITADA: ("Falta quitada", "linea"),
    EstadoMomento.SALIDA_FALTANTE: ("Salida faltante", "sin"),
    EstadoMomento.POR_INGRESO: ("Asistencia por corrección de ingreso", "termino"),
    EstadoMomento.NO_APLICA: ("Fuera de su periodo", "linea"),
    ERROR: ("No se pudo calcular", "error"),
}

# Orden de "Personal en este momento" (diseño aprobado, D-083).
ORDEN_HOY: tuple[str, ...] = (
    EstadoMomento.PRESENTE,
    EstadoMomento.EN_COMIDA,
    EstadoMomento.TERMINO,
    EstadoMomento.POR_LLEGAR,
    EstadoMomento.SIN_ENTRADA,
    # Solo con una falta marcada hoy por un administrador (P-019).
    EstadoMomento.FALTA,
    EstadoMomento.VACACIONES,
    EstadoMomento.DESCANSO,
    ERROR,
)

INCIDENCIAS: dict[str, str] = {
    Incidencia.FALTA: "Falta",
    Incidencia.RETARDO: "Retardo",
    Incidencia.SALIDA_FALTANTE: "Salida faltante",
    Incidencia.COMIDA_SIN_MARCAR: "Comida sin marcar",
    Incidencia.COMIDA_SIN_REGRESO: "Comida sin regreso",
    Incidencia.COMIDA_CORTA: "Comida corta",
    Incidencia.COMIDA_LARGA: "Comida larga",
    Incidencia.FUERA_DE_PUESTO: "Fuera de puesto",
    Incidencia.CHECO_EN_VACACIONES: "Checó en vacaciones",
    Incidencia.SECUENCIA_INCOMPLETA: "Secuencia incompleta",
    Incidencia.HORAS_DESORDENADAS: "Horas desordenadas",
    Incidencia.FUERA_DEL_PERIODO: "Checada fuera de su periodo",
    Incidencia.CHECADA_SUSTITUIDA: "Checada sustituida",
}

# Filtro de Asistencia: quienes no han registrado lo que les tocaba (P-019).
SIN_REGISTRAR = "SIN_REGISTRAR"
ESTADOS_SIN_REGISTRAR = (
    EstadoMomento.SIN_ENTRADA,
    EstadoMomento.FALTA,
    EstadoMomento.SALIDA_FALTANTE,
)

ACCIONES_FALTA: dict[AccionFalta, str] = {
    AccionFalta.MARCAR: "Marcar falta",
    AccionFalta.QUITAR: "Quitar falta",
    AccionFalta.DESHACER: "Deshacer ajuste de falta",
}

MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

# La barra de jornada va de 4 a.m. a 11 p.m. (diseño aprobado).
INICIO_BARRA = 4 * 60
FIN_BARRA = 23 * 60


def estado(valor: str) -> tuple[str, str]:
    return ESTADOS[valor]


def incidencias_texto(r: ResultadoDia | None) -> list[str]:
    if r is None:
        return []
    if r.falta is AjusteFalta.MARCADA:
        return ["Falta marcada"]
    return [INCIDENCIAS[i] for i in Incidencia if i in r.incidencias]


def duracion_texto(minutos: int) -> str:
    """25 min, 1 h, 2 h 5 min."""
    h, m = divmod(max(0, minutos), 60)
    if not h:
        return f"{m} min"
    return f"{h} h" + (f" {m} min" if m else "")


def que_dice(
    r: ResultadoDia | None, horario: Horario | None, zona_puesto: ZoneInfo, ahora: datetime
) -> str:
    """Lo que dice el sistema del día de una persona, en palabras (P-019).

    Las horas ya terminan en punto ("7:00 a.m."): no se les agrega otro.
    """
    if r is None:
        return "No se pudo calcular el día."
    if r.falta is AjusteFalta.MARCADA:
        return "Falta marcada por un administrador."
    if r.situacion is SituacionDia.NO_APLICA:
        return "Fuera de su periodo de trabajo."
    if r.vacaciones:
        return "De vacaciones, pero checó." if r.checadas else "De vacaciones."
    if r.situacion is SituacionDia.DESCANSO:
        return "Día de descanso."
    quitada = "Falta quitada por un administrador." if r.falta is AjusteFalta.QUITADA else ""
    m = marcas(r, zona_puesto)
    cerrado = r.situacion is SituacionDia.CERRADO
    if TipoChecada.ENTRADA not in m:
        if quitada:
            return quitada
        if not r.dia_laboral:
            return "Checó en su día de descanso, sin entrada."
        if cerrado:
            return "Nunca registró su entrada."
        if horario is None:
            return "No ha registrado su entrada."
        hora = hora_12(horario.hora_entrada)
        if not r.esperado:
            return f"Entra a las {hora}"
        inicio = datetime.combine(r.fecha, horario.hora_entrada, tzinfo=zona_puesto)
        tarde = int((ahora - inicio).total_seconds() // 60)
        return (
            f"No ha registrado su entrada: debía llegar a las {hora}"
            f" (hace {duracion_texto(tarde)})."
        )
    partes = []
    if r.entrada is None:
        partes.append(f"Checó en su día de descanso a las {m[TipoChecada.ENTRADA].texto}")
    elif r.entrada.retardo:
        partes.append(f"Entrada tardía por {duracion_texto(r.entrada.minutos_tarde)}.")
    elif r.entrada.minutos_tarde:
        partes.append(
            f"Llegó {duracion_texto(r.entrada.minutos_tarde)} tarde, dentro de la tolerancia."
        )
    else:
        partes.append("Llegó a tiempo.")
    if TipoChecada.SALIDA in m:
        partes.append(f"Salió a las {m[TipoChecada.SALIDA].texto}")
    elif cerrado:
        partes.append("No registró su salida.")
    elif TipoChecada.SALIDA_COMIDA in m and TipoChecada.REGRESO_COMIDA not in m:
        partes.append(f"En comida desde las {m[TipoChecada.SALIDA_COMIDA].texto}")
    return " ".join(partes)


def hora_12(instante: datetime | time) -> str:
    """7:05 a.m., 12:30 p.m."""
    h, m = instante.hour, instante.minute
    sufijo = "a.m." if h < 12 else "p.m."
    return f"{(h + 11) % 12 + 1}:{m:02d} {sufijo}"


def horario_texto(h: Horario) -> str:
    inicio = datetime.combine(date(2000, 1, 1), h.hora_entrada)
    return f"{hora_12(inicio)} a {hora_12(inicio + timedelta(minutes=h.duracion_min))}"


def fecha_larga(f: date) -> str:
    """Miércoles 2 de diciembre."""
    return f"{DIAS[f.weekday()].capitalize()} {f.day} de {MESES[f.month - 1]}"


def fecha_corta(f: date) -> str:
    """2 dic"""
    return f"{f.day} {MESES[f.month - 1][:3]}"


def mes_texto(año: int, mes: int) -> str:
    return f"{MESES[mes - 1].capitalize()} de {año}"


def telefono_texto(t: str) -> str:
    return f"{t[:3]} {t[3:6]} {t[6:]}" if len(t) == 10 else t


@dataclass(frozen=True, slots=True)
class Marca:
    """Hora vigente de una checada del día, ya con correcciones."""

    texto: str
    corregida: bool


def marcas(r: ResultadoDia | None, zona_puesto: ZoneInfo) -> dict[TipoChecada, Marca]:
    """Cada hora se muestra en la zona en que se registró (D-046)."""
    if r is None:
        return {}
    return {
        c.tipo: Marca(hora_12(a_local(c.instante, c.zona or zona_puesto)), c.corregida)
        for c in r.checadas
    }


def sin_marca(r: ResultadoDia | None, tipo: TipoChecada | None = None) -> str:
    """Qué se muestra donde falta una hora."""
    if r is None:
        return "Sin calcular"
    if r.vacaciones and not r.checadas:
        return "Vacaciones"
    if r.por_ingreso and r.falta is None:
        return "Según horario"
    if r.situacion is SituacionDia.DESCANSO:
        return "Descanso"
    # Si ya pasó su hora y la tolerancia, a la entrada no se le dice "aún no".
    tarde = tipo is TipoChecada.ENTRADA and r.esperado
    if r.situacion is SituacionDia.EN_CURSO and not tarde:
        return "Aún no"
    return "Sin registro"


def porcentaje_texto(v: float | None) -> str:
    return "Nadie debía llegar todavía" if v is None else f"{_numero(v)}%"


@dataclass(frozen=True, slots=True)
class Tramo:
    x: float  # porcentaje desde la izquierda
    ancho: float  # porcentaje
    color: str  # presente, comida o plan


def _pos(minuto: float) -> float:
    return max(0.0, min(100.0, (minuto - INICIO_BARRA) / (FIN_BARRA - INICIO_BARRA) * 100))


def _minuto(instante: datetime, zona: ZoneInfo) -> int:
    local = a_local(instante, zona)
    return local.hour * 60 + local.minute


def jornada(
    r: ResultadoDia | None,
    zona_puesto: ZoneInfo,
    horario: Horario | None,
    ahora: datetime,
) -> list[Tramo]:
    """Tramos de la barra: trabajo (azul), comida (amarillo) o lo esperado (punteado).

    Se dibuja en la hora local del puesto. Si las horas vienen desordenadas
    (anomalía), no se dibuja nada inventado: solo los tramos que tienen sentido.
    """
    if r is None:
        return []
    hora = {c.tipo: _minuto(c.instante, zona_puesto) for c in r.checadas}
    entrada = hora.get(TipoChecada.ENTRADA)
    if entrada is None:
        if (
            horario is not None
            and r.dia_laboral
            and not r.vacaciones
            and r.situacion in (SituacionDia.EN_CURSO, SituacionDia.CERRADO)
        ):
            ini = horario.hora_entrada.hour * 60 + horario.hora_entrada.minute
            a, b = _pos(ini), _pos(ini + horario.duracion_min)
            return [Tramo(round(a, 2), round(b - a, 2), "plan")] if b > a else []
        return []
    if r.situacion is SituacionDia.EN_CURSO:
        abierta: int | None = _minuto(ahora, zona_puesto)
    else:
        abierta = None
    comida = hora.get(TipoChecada.SALIDA_COMIDA)
    regreso = hora.get(TipoChecada.REGRESO_COMIDA)
    salida = hora.get(TipoChecada.SALIDA)
    ultima = max(hora.values())
    cierre = salida if salida is not None else (abierta if abierta is not None else ultima + 15)
    tramos: list[Tramo] = []

    def tramo(a: int | None, b: int | None, color: str) -> None:
        if a is None or b is None or b <= a:
            return
        x0, x1 = _pos(a), _pos(b)
        if x1 > x0:
            tramos.append(Tramo(round(x0, 2), round(x1 - x0, 2), color))

    if comida is None:
        tramo(entrada, cierre, "presente")
    else:
        tramo(entrada, comida, "presente")
        fin_comida = regreso if regreso is not None else (abierta or comida + 15)
        tramo(comida, fin_comida, "comida")
        if regreso is not None:
            tramo(regreso, cierre, "presente")
    return tramos


def jornada_texto(r: ResultadoDia | None, zona_puesto: ZoneInfo) -> str:
    """Texto equivalente a la barra, para lectores de pantalla."""
    if r is None:
        return "Sin calcular"
    m = marcas(r, zona_puesto)
    nombres = {
        TipoChecada.ENTRADA: "Entrada",
        TipoChecada.SALIDA_COMIDA: "Salida a comer",
        TipoChecada.REGRESO_COMIDA: "Regreso de comer",
        TipoChecada.SALIDA: "Salida",
    }
    partes = [
        f"{nombres[t]} {m[t].texto}{' (corregida)' if m[t].corregida else ''}"
        for t in TipoChecada
        if t in m
    ]
    return ", ".join(partes) or sin_marca(r)


@dataclass(frozen=True, slots=True)
class Barra:
    """Una fila de gráfica de barras horizontales."""

    nombre: str
    valor: float
    texto: str
    color: str
    ancho: float  # porcentaje
    href: str | None = None


def barras(
    filas: list[tuple[str, float | None, str, str | None]], maximo: float | None = None
) -> list[Barra]:
    """``(nombre, valor, color, enlace)``; valor ``None`` = sin datos."""
    tope = maximo if maximo is not None else max((v or 0 for _, v, _, _ in filas), default=0)
    tope = tope or 1
    salida = []
    for nombre, valor, color, href in filas:
        if valor is None:
            salida.append(Barra(nombre, 0, "Sin datos", color, 0, href))
            continue
        texto = f"{_numero(valor)}%" if maximo == 100 else _numero(valor)
        salida.append(Barra(nombre, valor, texto, color, round(100 * valor / tope, 2), href))
    return salida


def _numero(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


@dataclass(frozen=True, slots=True)
class Columna:
    fecha: date
    valor: int
    alto: float  # porcentaje
    y: float  # porcentaje desde arriba
    x: float
    ancho: float
    href: str
    texto: str


def columnas(
    datos: list[tuple[date, int, str]], que: str, tope: int | None = None
) -> list[Columna]:
    """Una columna por día: ``(fecha, valor, enlace)``. ``tope``: el valor de la columna
    más alta (por omisión, el mayor de los datos; 100 para porcentajes)."""
    if not datos:
        return []
    tope = tope or max(v for _, v, _ in datos) or 1
    paso = 100 / len(datos)
    hueco = min(1.5, paso * 0.2)
    return [
        Columna(
            f,
            v,
            round(84 * v / tope, 2),
            round(100 - 84 * v / tope, 2),
            round(i * paso + hueco / 2, 2),
            round(paso - hueco, 2),
            href,
            f"{fecha_larga(f)}: {v} {que}",
        )
        for i, (f, v, href) in enumerate(datos)
    ]
