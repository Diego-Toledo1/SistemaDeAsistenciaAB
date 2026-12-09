"""Panel, Bitácora (D-058, D-132): filtros, textos en español y enlaces."""

from __future__ import annotations

import ast
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.panel import consultas as q
from asistencia.panel.bitacora import ACCIONES
from asistencia.personal.models import Empleado
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/bitacora/"
CDMX = ZoneInfo(q.ZONA_PANEL)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_bit", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _hace(dias: int) -> datetime:
    return timezone.now() - timedelta(days=dias)


def _nueva(accion: str, actor: User | None = None, dias: int = 0, **kw: object) -> Bitacora:
    return Bitacora.objects.create(accion=accion, actor=actor, creada_en=_hace(dias), **kw)


def test_toda_accion_del_codigo_tiene_texto() -> None:
    """Una acción nueva sin texto saldría en la bitácora con su clave en inglés técnico."""
    raiz = Path(__file__).resolve().parents[2] / "src" / "asistencia"
    faltan = set()
    for f in raiz.rglob("*.py"):
        texto = f.read_text(encoding="utf-8")
        if "Bitacora.objects.create" not in texto and "anotar(" not in texto:
            continue
        for n in ast.walk(ast.parse(texto)):
            v = n.value if isinstance(n, ast.Constant) else None
            if isinstance(v, str) and "_" in v and v.replace("_", "").isalpha() and v.isupper():
                faltan.add(v)
    # Constantes que no son acciones de bitácora.
    ajenas = {"REGISTRO_E_INCIDENCIA"}
    assert faltan - ajenas - set(ACCIONES) == set()


def test_exige_administrador() -> None:
    assert Client().get(LISTA).status_code == 404


def test_lista_con_textos_y_enlaces(cliente: Client, jefe: User, empleado: Empleado) -> None:
    _nueva("EMPLEADO_BAJA", jefe, objeto_tipo="Empleado", objeto_id=str(empleado.pk))
    _nueva(
        "FALTA_MARCADA",
        jefe,
        objeto_tipo="Empleado",
        objeto_id=str(empleado.pk),
        detalle={"fecha": "2026-12-01"},
    )
    _nueva("ACCESO_ADMIN", jefe)
    _nueva(
        "CONTRASENA_RESTABLECIDA",
        objeto_tipo="User",
        objeto_id=str(jefe.pk),
        detalle={"origen": "servidor"},
    )
    _nueva("ALGO_DESCONOCIDO", jefe)
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/bitacora/"' in html
    assert (
        f'Dio de baja a <a href="/panel/empleados/{empleado.pk}/">{empleado.nombre_completo}</a>'
        in html
    )
    assert "Marcó falta a" in html and "Día: 01/12/2026." in html
    assert "Entró al panel" in html and "Servidor (comando)" in html
    assert "ALGO_DESCONOCIDO" in html and "Otros" in html
    assert "5 acciones" in html


def test_filtros(cliente: Client, jefe: User) -> None:
    otro = User.objects.create_user(username="admin_dos", is_staff=True)
    _nueva("ACCESO_ADMIN", jefe)
    _nueva(
        "REGLAS_NUEVA_VERSION",
        otro,
        objeto_tipo="ConfiguracionReglas",
        objeto_id="x",
        detalle={"desde": "2026-12-10", "cambios": ["Tolerancia de entrada"], "reemplaza": ""},
    )
    _nueva("ACCESO_ADMIN", jefe, dias=20)
    html = cliente.get(LISTA, {"admin": otro.pk}).content.decode()
    assert "1 acción" in html and "Guardó reglas nuevas" in html
    assert "Cambió: Tolerancia de entrada." in html and 'href="/panel/reglas/"' in html
    html = cliente.get(LISTA, {"tipo": "accesos"}).content.decode()
    assert "1 acción" in html and "Guardó reglas" not in html
    desde = (timezone.now().astimezone(CDMX) - timedelta(days=30)).date().isoformat()
    html = cliente.get(LISTA, {"desde": desde}).content.decode()
    assert "3 acciones" in html
    html = cliente.get(LISTA, {"admin": "ninguno"}).content.decode()
    assert "0 acciones" in html and "No hay acciones con estos filtros" in html


def test_por_omision_los_ultimos_7_dias(cliente: Client, jefe: User) -> None:
    _nueva("ACCESO_ADMIN", jefe, dias=8)
    _nueva("ACCESO_ADMIN", jefe, dias=1)
    assert "1 acción" in cliente.get(LISTA).content.decode()


@pytest.mark.parametrize(
    "params",
    [
        {"desde": "\uff12\uff10\uff12\uff16-12-01"},
        {"desde": "2026-02-30"},
        {"hasta": "<script>"},
        {"admin": "' OR 1=1"},
        {"admin": "\uff11"},
        {"tipo": "nada"},
        {"p": "999"},
        {"p": "-1"},
    ],
)
def test_parametros_raros(cliente: Client, jefe: User, params: dict[str, str]) -> None:
    _nueva("ACCESO_ADMIN", jefe)
    r = cliente.get(LISTA, params)
    html = r.content.decode()
    assert r.status_code == 200 and "<script>" not in html and "1 acción" in html


def test_fechas_al_reves_se_intercambian(cliente: Client, jefe: User) -> None:
    _nueva("ACCESO_ADMIN", jefe, dias=2)
    hoy = timezone.now().astimezone(CDMX).date()
    html = cliente.get(
        LISTA, {"desde": hoy.isoformat(), "hasta": (hoy - timedelta(days=5)).isoformat()}
    ).content.decode()
    assert "se intercambiaron" in html and "1 acción" in html


def test_texto_de_la_bitacora_se_escapa(cliente: Client, jefe: User) -> None:
    _nueva(
        "CATALOGO_CAMBIADO",
        jefe,
        objeto_tipo="Zona",
        objeto_id="999999",
        detalle={"antes": {"nombre": "<b>x</b>"}, "despues": {"nombre": "<i>y</i>"}},
    )
    html = cliente.get(LISTA).content.decode()
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_solo_lectura(cliente: Client) -> None:
    assert cliente.post(LISTA).status_code == 405


@pytest.mark.parametrize(
    "params", [{"hasta": "9999-12-31"}, {"desde": "9999-12-31"}, {"desde": "0001-01-01"}]
)
def test_fechas_extremas(cliente: Client, jefe: User, params: dict[str, str]) -> None:
    """Regresión: 9999-12-31 desbordaba la fecha y daba error 500."""
    _nueva("ACCESO_ADMIN", jefe)
    r = cliente.get(LISTA, params)
    assert r.status_code == 200 and "1 acción" in r.content.decode()


def test_detalle_raro_no_rompe_la_pagina(cliente: Client, jefe: User) -> None:
    """La tabla no se puede corregir: un renglón raro no debe romperla para siempre."""
    _nueva(
        "CATALOGO_CAMBIADO",
        jefe,
        objeto_tipo="Zona",
        objeto_id="1",
        detalle={"antes": "x", "despues": ["y"]},
    )
    _nueva(
        "CELULAR_SUSPENDIDO",
        jefe,
        objeto_tipo="Dispositivo",
        objeto_id="zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz",
        detalle={"puesto_id": "abc"},
    )
    _nueva(
        "REGLAS_NUEVA_VERSION",
        jefe,
        objeto_tipo="ConfiguracionReglas",
        objeto_id="x",
        detalle={"desde": 5, "cambios": "Tolerancia"},
    )
    _nueva(
        "FALTA_MARCADA",
        jefe,
        objeto_tipo="Empleado",
        objeto_id="no-es-numero",
        detalle=["lista", "en", "vez", "de", "dict"],
    )
    _nueva("VACACIONES_REGISTRADAS", jefe, detalle={"empleado": None, "primer_dia": {}})
    r = cliente.get(LISTA)
    html = r.content.decode()
    assert r.status_code == 200 and "5 acciones" in html
    assert "Cambió: T, o" not in html
