"""Bitácora (D-058, D-132): qué hizo cada administrador, con filtros por periodo,
administrador y tipo de acción.

La bitácora no guarda datos personales ni motivos: el nombre de la persona, el
horario o el puesto se buscan al mostrarla, con enlace a su pantalla.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos.models import Dispositivo
from asistencia.panel import consultas as q
from asistencia.panel.acceso import solo_administradores
from asistencia.panel.celulares import lugar
from asistencia.panel.consultas import PRIMERA_FECHA
from asistencia.panel.views import _pagina, _paginar, _url
from asistencia.personal.models import Empleado, Horario
from asistencia.reportes.models import NIVELES as NIVELES_REPORTE
from asistencia.reportes.models import PERIODOS as PERIODOS_REPORTE

SECCION = "bitacora"
DIAS_POR_OMISION: Final = 7
_ZONA = ZoneInfo(q.ZONA_PANEL)

GRUPOS: Final = {
    "personal": "Personal",
    "asistencia": "Asistencia",
    "horarios": "Horarios",
    "catalogos": "Catálogos",
    "celulares": "Celulares",
    "reglas": "Reglas",
    "reportes": "Reportes",
    "accesos": "Accesos y seguridad",
}

# Acción -> (grupo, qué se hizo). Lo que no esté aquí se muestra tal cual.
ACCIONES: Final[dict[str, tuple[str, str]]] = {
    "EMPLEADO_ALTA": ("personal", "Dio de alta a"),
    "EMPLEADOS_IMPORTADOS": ("personal", "Importó empleados desde Excel"),
    "EMPLEADO_DATOS": ("personal", "Cambió los datos de"),
    "EMPLEADO_BAJA": ("personal", "Dio de baja a"),
    "EMPLEADO_BAJA_DESHECHA": ("personal", "Deshizo la baja de"),
    "EMPLEADO_PUESTO": ("personal", "Cambió de puesto a"),
    "EMPLEADO_INGRESO": ("personal", "Corrigió la fecha de ingreso de"),
    "VACACIONES_REGISTRADAS": ("personal", "Registró vacaciones de"),
    "VACACIONES_CANCELADAS": ("personal", "Canceló vacaciones de"),
    "REGISTRO_MANUAL": ("asistencia", "Hizo un registro manual de"),
    "CHECADA_AJUSTADA": ("asistencia", "Ajustó la hora de una checada de"),
    "CHECADA_ANULADA": ("asistencia", "Anuló una checada de"),
    "FALTA_MARCADA": ("asistencia", "Marcó falta a"),
    "FALTA_QUITADA": ("asistencia", "Quitó la falta a"),
    "FALTA_DESHECHA": ("asistencia", "Deshizo el ajuste de falta de"),
    "INCIDENCIA_REVISADA": ("asistencia", "Revisó una incidencia de"),
    "MENSAJE_ATENDIDO": ("asistencia", "Atendió una duda de"),
    "HORARIO_CREADO": ("horarios", "Agregó el horario"),
    "HORARIO_CAMBIADO": ("horarios", "Cambió el horario"),
    "HORARIO_ACTIVADO": ("horarios", "Reactivó el horario"),
    "HORARIO_DESACTIVADO": ("horarios", "Desactivó el horario"),
    "EMPLEADO_HORARIO": ("horarios", "Cambió el horario de"),
    "CATALOGO_CREADO": ("catalogos", "Agregó"),
    "CATALOGO_CAMBIADO": ("catalogos", "Cambió el nombre de"),
    "CATALOGO_DESACTIVADO": ("catalogos", "Desactivó"),
    "CATALOGO_REACTIVADO": ("catalogos", "Reactivó"),
    "CODIGO_ACTIVACION_GENERADO": ("celulares", "Generó un código de activación para"),
    "CELULAR_ACTIVADO": ("celulares", "Se activó un celular en"),
    "CELULAR_SUSPENDIDO": ("celulares", "Suspendió un celular de"),
    "CELULAR_REACTIVADO": ("celulares", "Reactivó un celular de"),
    "CELULAR_REVOCADO": ("celulares", "Revocó un celular de"),
    "REGLAS_NUEVA_VERSION": ("reglas", "Guardó reglas nuevas"),
    "REPORTE_VERIFICADO": ("reportes", "Verificó el reporte"),
    "REPORTE_EXPORTADO": ("reportes", "Exportó el reporte"),
    "REPORTE_CONTRASENA_VISTA": ("reportes", "Vio la contraseña de los reportes"),
    "REPORTE_CONTRASENA_RESTABLECIDA": (
        "reportes",
        "Pidió una contraseña nueva de los reportes (llave perdida)",
    ),
    "ACCESO_ADMIN": ("accesos", "Entró al panel"),
    "ACCESO_BLOQUEADO": ("accesos", "Bloqueo por demasiados intentos"),
    "SEGUNDO_FACTOR_CONFIGURADO": ("accesos", "Configuró la app de códigos"),
    "SEGUNDO_FACTOR_CIFRADO": (
        "accesos",
        "Se cifraron en la base las claves de las apps de códigos",
    ),
    "CODIGOS_RESPALDO_GENERADOS": ("accesos", "Generó códigos de respaldo"),
    "CODIGO_RESPALDO_USADO": ("accesos", "Usó un código de respaldo"),
    "CONTRASENA_TEMPORAL_USADA": ("accesos", "Entró con su contraseña temporal"),
    "CONTRASENA_CAMBIADA": ("accesos", "Cambió su contraseña"),
    "CONTRASENA_RESTABLECIDA": ("accesos", "Contraseña temporal nueva para"),
    "ADMINISTRADOR_CREADO": ("accesos", "Cuenta de administrador nueva:"),
    "ADMINISTRADOR_DESACTIVADO": ("accesos", "Desactivó al administrador"),
    "ADMINISTRADOR_REACTIVADO": ("accesos", "Reactivó al administrador"),
}

_CATALOGOS: Final = {
    "Empresa": (Empresa, "la empresa"),
    "Zona": (Zona, "la zona"),
    "Ciudad": (Ciudad, "la ciudad"),
    "Servicio": (Servicio, "el servicio"),
    "Puesto": (Puesto, "el puesto"),
}


@dataclass(frozen=True, slots=True)
class Renglon:
    b: Bitacora
    quien: str
    grupo: str
    que: str
    objeto: str
    href: str
    extra: str


def _entero(valor: Any) -> int | None:
    texto = str(valor) if valor is not None else ""
    return int(texto) if texto.isascii() and texto.isdigit() and len(texto) < 10 else None


def _dict(valor: Any) -> dict[str, Any]:
    """El detalle solo se lee si es un diccionario: la tabla no se puede corregir,
    y un renglón raro no debe romper la página para siempre."""
    return valor if isinstance(valor, dict) else {}


def _uuid(valor: str) -> str | None:
    try:
        return str(uuid.UUID(valor))
    except (ValueError, TypeError, AttributeError):
        return None


def _fecha(valor: Any) -> str:
    texto = str(valor)
    if len(texto) != 10 or not texto.isascii():
        return ""
    try:
        return f"{date.fromisoformat(texto):%d/%m/%Y}"
    except ValueError:
        return ""


def _empleado_de(b: Bitacora) -> int | None:
    if b.objeto_tipo == "Empleado":
        return _entero(b.objeto_id)
    d = _dict(b.detalle)
    return _entero(d.get("empleado"))


def _puesto_de(b: Bitacora) -> int | None:
    d = _dict(b.detalle)
    return _entero(d.get("puesto_id"))


_PERIODOS_TEXTO: Final = {
    "DIARIO": "diario",
    "SEMANAL": "semanal",
    "MENSUAL": "mensual",
    "ANUAL": "anual",
}


def _verificado(d: dict[str, Any], empresas: dict[int, str]) -> tuple[str, str]:
    """Qué reporte se verificó y lo que tomó, en palabras."""
    empresa = empresas.get(_entero(d.get("empresa")) or 0, "")
    periodo = _PERIODOS_TEXTO.get(str(d.get("periodo")), "")
    objeto = f"{periodo} de {empresa}".strip() if empresa else periodo
    partes = []
    if (desde := _fecha(d.get("desde"))) and (hasta := _fecha(d.get("hasta"))):
        partes.append(f"Días del {desde} al {hasta}.")
    if (s := _entero(d.get("segundos"))) is not None:
        m, seg = divmod(s, 60)
        partes.append(f"Tiempo: {m} min {seg} s." if m else f"Tiempo: {seg} s.")
    if (n := _entero(d.get("anomalias"))) is not None:
        partes.append(f"Días con anomalías: {n}.")
    corr = _dict(d.get("correcciones"))
    total = sum(v for v in corr.values() if isinstance(v, int) and not isinstance(v, bool))
    partes.append(f"Correcciones mientras verificaba: {total}." if total else "Sin correcciones.")
    return objeto, " ".join(partes)


def renglones(bitacoras: list[Bitacora]) -> list[Renglon]:
    """Cada entrada en español, con lo que se buscó en una consulta por tipo."""
    emp_ids = {i for b in bitacoras if (i := _empleado_de(b)) is not None}
    empleados = {e.pk: e.nombre_completo for e in Empleado.objects.filter(pk__in=emp_ids)}
    hor_ids = {i for b in bitacoras if b.objeto_tipo == "Horario" and (i := _entero(b.objeto_id))}
    horarios = {h.pk: h.nombre for h in Horario.objects.filter(pk__in=hor_ids)}
    pst_ids = {i for b in bitacoras if (i := _puesto_de(b)) is not None}
    puestos = {
        p.pk: lugar(p)
        for p in Puesto.objects.filter(pk__in=pst_ids).select_related("servicio__ciudad__zona")
    }
    cat: dict[tuple[str, int], str] = {}
    for tipo, (modelo, _) in _CATALOGOS.items():
        ids = {i for b in bitacoras if b.objeto_tipo == tipo and (i := _entero(b.objeto_id))}
        for o in modelo.objects.filter(pk__in=ids):  # type: ignore[attr-defined]
            cat[(tipo, o.pk)] = o.nombre
    emp_rep = {
        i
        for b in bitacoras
        if b.accion in ("REPORTE_VERIFICADO", "REPORTE_EXPORTADO")
        and (i := _entero(_dict(b.detalle).get("empresa")))
    }
    cat_empresas = {x.pk: x.nombre for x in Empresa.objects.filter(pk__in=emp_rep)}
    usr_ids = {i for b in bitacoras if b.objeto_tipo == "User" and (i := _entero(b.objeto_id))}
    usuarios = {u.pk: u.username for u in User.objects.filter(pk__in=usr_ids)}
    disp_ids = {
        du for b in bitacoras if b.objeto_tipo == "Dispositivo" and (du := _uuid(b.objeto_id))
    }
    dispositivos = {str(d.pk): d.nombre for d in Dispositivo.objects.filter(pk__in=disp_ids)}

    salida = []
    for b in bitacoras:
        grupo, que = ACCIONES.get(b.accion, ("", b.accion))
        d = _dict(b.detalle)
        objeto = href = extra = ""
        if (e := _empleado_de(b)) is not None and grupo in ("personal", "asistencia", "horarios"):
            objeto = empleados.get(e, "(persona que ya no existe)")
            href = reverse("panel:empleado", args=[e]) if e in empleados else ""
        elif b.objeto_tipo == "Horario" and (h := _entero(b.objeto_id)):
            objeto = horarios.get(h, "")
            href = reverse("panel:horarios") + "?inactivos=1"
        elif b.objeto_tipo in _CATALOGOS and (c := _entero(b.objeto_id)):
            nombre = cat.get((b.objeto_tipo, c), "")
            objeto = f"{_CATALOGOS[b.objeto_tipo][1]} {nombre}".strip()
            href = reverse("panel:catalogos") + "?inactivos=1"
            if b.accion == "CATALOGO_CAMBIADO":
                antes = str(_dict(d.get("antes")).get("nombre") or "")
                despues = str(_dict(d.get("despues")).get("nombre") or "")
                extra = f"Antes: {antes}. Después: {despues}." if antes and despues else ""
        elif grupo == "celulares":
            puesto = _puesto_de(b)
            objeto = puestos.get(puesto, "") if puesto is not None else ""
            if b.objeto_tipo == "Dispositivo" and b.objeto_id in dispositivos:
                extra = f"Celular: {dispositivos[b.objeto_id]}."
            href = _url("panel:celulares", estado="todos", puesto=puesto) if objeto else ""
        elif b.objeto_tipo == "ConfiguracionReglas":
            href = reverse("panel:reglas")
            desde = _fecha(d.get("desde"))
            objeto = f"desde el {desde}" if desde else ""
            lista = d.get("cambios")
            nombres = [str(x) for x in lista] if isinstance(lista, list) else []
            extra = ("Cambió: " + ", ".join(nombres) + ".") if nombres else ""
            if d.get("reemplaza"):
                extra += " Reemplaza otra versión de esa fecha."
        elif b.accion in ("REPORTE_CONTRASENA_VISTA", "REPORTE_CONTRASENA_RESTABLECIDA"):
            mes = str(d.get("mes", ""))
            objeto = f"del mes {mes}" if len(mes) == 7 and mes[4] == "-" else ""
            n, tope = _entero(d.get("reemplazo")), _entero(d.get("permitidos"))
            if b.accion == "REPORTE_CONTRASENA_RESTABLECIDA" and n and tope is not None:
                extra = (
                    f"Fuera del límite: reemplazo {n}; se permiten {tope} por mes."
                    if d.get("fuera_del_limite") is True
                    else f"Reemplazo {n} de {tope}."
                )
        elif b.accion in ("REPORTE_VERIFICADO", "REPORTE_EXPORTADO"):
            objeto, extra = _verificado(d, cat_empresas)
            if b.accion == "REPORTE_EXPORTADO":
                formato = {"xlsx": "Excel", "pdf": "PDF"}.get(str(d.get("formato")), "")
                mes = str(d.get("contrasena_mes", ""))
                extra = " ".join(
                    x
                    for x in (
                        f"Formato: {formato}." if formato else "",
                        f"Contraseña del mes {mes}." if len(mes) == 7 else "",
                    )
                    if x
                )
            href = _url(
                "panel:reportes",
                empresa=_entero(d.get("empresa")),
                lugar=f"{d.get('nivel')}-{_entero(d.get('lugar'))}"
                if d.get("nivel") in NIVELES_REPORTE and _entero(d.get("lugar"))
                else "",
                periodo=d.get("periodo") if d.get("periodo") in PERIODOS_REPORTE else "",
                fecha=d.get("desde") if _fecha(d.get("desde")) else "",
            )
        elif b.objeto_tipo == "User" and (uid := _entero(b.objeto_id)):
            objeto = usuarios.get(uid, "")
            href = reverse("panel:administradores") if objeto else ""
        if b.accion == "ACCESO_BLOQUEADO" and b.objeto_tipo == "Dispositivo":
            que = "Bloqueo de un celular por demasiados intentos"
            extra = f"Celular: {dispositivos.get(b.objeto_id, '')}."
        if b.accion.startswith(("FALTA_", "INCIDENCIA_", "MENSAJE_")) and d.get("fecha"):
            extra = f"Día: {_fecha(d['fecha'])}."
        if b.accion == "EMPLEADOS_IMPORTADOS":
            n_imp, l_imp, h_imp = (_entero(d.get(k)) for k in ("empleados", "lugares", "horarios"))
            extra = " ".join(
                x
                for x in (
                    f"Personas: {n_imp}." if n_imp is not None else "",
                    f"Lugares nuevos: {l_imp}." if l_imp else "",
                    f"Horarios nuevos: {h_imp}." if h_imp else "",
                )
                if x
            )
            href = reverse("panel:empleados")
        if b.accion.startswith("VACACIONES_"):
            extra = f"Del {_fecha(d.get('primer_dia'))} al {_fecha(d.get('ultimo_dia'))}."
        if b.actor is not None:
            quien = b.actor.get_username()
        elif d.get("origen") == "servidor":
            quien = "Servidor (comando)"
        else:
            quien = "Sistema"
        salida.append(Renglon(b, quien, GRUPOS.get(grupo, "Otros"), que, objeto, href, extra))
    return salida


def _leer_fecha(valor: str | None, maximo: date) -> date | None:
    """Fecha del filtro; fuera de rango o inválida, como si no viniera."""
    valor = (valor or "").strip()
    if len(valor) != 10 or not valor.isascii():
        return None
    try:
        f = date.fromisoformat(valor)
    except ValueError:
        return None
    return f if PRIMERA_FECHA <= f <= maximo else None


def _filtrar(
    qs: QuerySet[Bitacora], desde: date, hasta: date, admin: str, grupo: str
) -> QuerySet[Bitacora]:
    inicio = datetime.combine(desde, time.min, _ZONA)
    fin = datetime.combine(hasta + timedelta(days=1), time.min, _ZONA)
    qs = qs.filter(creada_en__gte=inicio, creada_en__lt=fin)
    if admin == "ninguno":
        qs = qs.filter(actor__isnull=True)
    elif (pk := _entero(admin)) is not None:
        qs = qs.filter(actor_id=pk)
    if grupo == "otros":
        qs = qs.exclude(accion__in=list(ACCIONES))
    elif grupo in GRUPOS:
        qs = qs.filter(accion__in=[a for a, (g, _) in ACCIONES.items() if g == grupo])
    return qs


@solo_administradores
@require_GET
def lista(request: HttpRequest) -> HttpResponse:
    hoy = q.hoy_panel(timezone.now())
    maximo = q.hoy_mas_adelantado(timezone.now())
    hasta = _leer_fecha(request.GET.get("hasta"), maximo) or hoy
    desde = _leer_fecha(request.GET.get("desde"), maximo) or max(
        PRIMERA_FECHA, hasta - timedelta(days=DIAS_POR_OMISION - 1)
    )
    aviso = ""
    if desde > hasta:
        desde, hasta = hasta, desde
        aviso = "Las fechas venían al revés: se intercambiaron."
    admin = request.GET.get("admin", "")
    admin = admin if admin == "ninguno" or _entero(admin) is not None else ""
    grupo = request.GET.get("tipo", "")
    grupo = grupo if grupo in GRUPOS or grupo == "otros" else ""
    qs = _filtrar(
        Bitacora.objects.select_related("actor").order_by("-creada_en", "-id"),
        desde,
        hasta,
        admin,
        grupo,
    )
    pagina, resto = _paginar(request, qs)
    admins = list(User.objects.filter(is_staff=True).order_by("username"))
    return _pagina(
        request,
        "panel/bitacora.html",
        SECCION,
        filas=renglones(list(pagina.object_list)),
        pagina=pagina,
        resto=resto,
        total=pagina.paginator.count,
        desde=desde,
        hasta=hasta,
        aviso=aviso,
        admin=admin,
        admins=admins,
        grupo=grupo,
        grupos=[*GRUPOS.items(), ("otros", "Otros")],
        filtrado=any(request.GET.get(k) for k in ("desde", "hasta", "admin", "tipo")),
        maximo=maximo,
    )
