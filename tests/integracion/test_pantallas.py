"""Rutas JSON y páginas del celular (P-015, parte 4)."""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.celular.acceso import COOKIE_CELULAR
from asistencia.celular.api import _ERRORES, hora_12
from asistencia.dispositivos import servicios as celulares
from asistencia.personal.models import Empleado
from asistencia.registros import dudas, servicios
from asistencia.registros.models import Checada

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

IDENTIFICAR = "/celular/api/identificar/"
CHECAR = "/celular/api/checar/"
DUDA = "/celular/api/duda/"
NOMBRE = "persona ficticia uno"


@pytest.fixture
def activado(puesto: Puesto, admin: User) -> celulares.CelularActivado:
    return celulares.activar(celulares.generar_codigo(puesto, admin).codigo)


@pytest.fixture
def cliente(activado: celulares.CelularActivado) -> Client:
    c = Client()
    c.cookies[COOKIE_CELULAR] = activado.token
    return c


def _post(cliente: Client, ruta: str, datos: Any, **extra: Any) -> Any:
    return cliente.post(ruta, json.dumps(datos), content_type="application/json", **extra)


def _ficha(cliente: Client) -> str:
    return str(_post(cliente, IDENTIFICAR, {"nombre": NOMBRE}).json()["ficha"])


def _checada(ficha: str, **cambios: Any) -> dict[str, Any]:
    return {"ficha": ficha, "tipo": "ENTRADA", "id_solicitud": str(uuid.uuid4()), **cambios}


@pytest.mark.parametrize(
    ("hora", "texto"),
    [
        (0, "12:05 a.m."),
        (7, "7:05 a.m."),
        (11, "11:05 a.m."),
        (12, "12:05 p.m."),
        (15, "3:05 p.m."),
        (23, "11:05 p.m."),
    ],
)
def test_hora_de_12(hora: int, texto: str) -> None:
    assert hora_12(datetime(2026, 11, 30, hora, 5, tzinfo=UTC)) == texto


def test_identificar_y_checar(cliente: Client, empleado: Empleado) -> None:
    momento = datetime(2026, 11, 30, 20, 4, tzinfo=UTC)  # 15:04 en Cancún
    with patch("django.utils.timezone.now", return_value=momento):
        r = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE})
        assert r.status_code == 200
        assert "no-store" in r["Cache-Control"]
        d = r.json()
        assert set(d) == {
            "ficha",
            "nombre",
            "empresa",
            "puesto",
            "siguiente",
            "reciente",
            "duda",
            "ahora",
        }
        assert d["duda"] is None  # sin entrada no hay duda (D-063)
        assert (d["nombre"], d["empresa"], d["puesto"], d["siguiente"], d["reciente"]) == (
            "Persona Ficticia Uno",
            "Empresa ficticia",
            None,
            "ENTRADA",
            None,
        )
        assert d["ahora"] == int(momento.timestamp() * 1000)
        cuerpo = _checada(
            d["ficha"], ubicacion={"latitud": 21.1, "longitud": -86.8, "precision": 9}
        )
        for _ in range(2):  # el reintento responde igual
            r = _post(cliente, CHECAR, cuerpo)
            assert r.status_code == 200
            assert (r.json()["tipo"], r.json()["hora"]) == ("ENTRADA", "3:04 p.m.")
        c = Checada.objects.get()
        assert str(c.latitud) == "21.100000"
        d = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE}).json()
        assert (d["siguiente"], d["reciente"]) == (None, {"tipo": "ENTRADA", "hora": "3:04 p.m."})
        assert d["duda"]["restantes"] == 3 and d["duda"]["ficha"] != d["ficha"]


def test_identificar_da_la_empresa_de_la_persona(
    cliente: Client, empleado: Empleado, puesto: Puesto
) -> None:
    """D-078 y D-080: en un mismo puesto, cada quien ve el título de su empresa."""
    otra = Empresa.objects.create(nombre="Otra <b>empresa</b> & cía")
    Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=otra,
        puesto=puesto,
        fecha_alta=empleado.fecha_alta,
    )
    uno = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE}).json()
    dos = _post(cliente, IDENTIFICAR, {"nombre": "persona ficticia dos"}).json()
    assert uno["empresa"] == "Empresa ficticia"
    # Va tal cual en JSON; la pantalla lo pone como texto, no como HTML.
    assert dos["empresa"] == "Otra <b>empresa</b> & cía"


def test_identificar_sin_encontrar_no_da_empresa(cliente: Client, empleado: Empleado) -> None:
    d = _post(cliente, IDENTIFICAR, {"nombre": "nadie con este nombre"}).json()
    assert d == {"error": "nombre_no_encontrado", "ahora": d["ahora"]}


@pytest.mark.parametrize("lugar", [None, "x", [], 5, {}, {"latitud": "x"}, {"latitud": [[]]}])
def test_ubicacion_rara_no_impide_checar(
    cliente: Client, empleado: Empleado, lugar: object
) -> None:
    r = _post(cliente, CHECAR, _checada(_ficha(cliente), ubicacion=lugar))
    assert r.status_code == 200
    assert Checada.objects.get().latitud is None


def test_todo_error_tiene_respuesta() -> None:
    def hijas(clase: type[Any]) -> set[type[Any]]:
        return {h for d in clase.__subclasses__() for h in {d} | hijas(d)}

    assert set(_ERRORES) == hijas(servicios.ErrorDeChecada)
    codigos = [c for _, c in _ERRORES.values()]
    js = finders.find("celular/celular.js")
    assert isinstance(js, str)
    with open(js, encoding="utf-8") as archivo:
        texto = archivo.read()
    # Los que no tienen pantalla propia caen en "No se pudo registrar".
    for codigo in set(codigos) - {"solicitud_invalida", "fallo"}:
        assert f'case "{codigo}"' in texto, codigo


@pytest.mark.parametrize("error", list(_ERRORES))
def test_errores_solo_llevan_codigo(
    cliente: Client, empleado: Empleado, error: type[servicios.ErrorDeChecada]
) -> None:
    estado, codigo = _ERRORES[error]
    # El límite de dudas es un número público (D-101); los demás no llevan datos.
    falla = dudas.LimiteDeDudas(3) if error is dudas.LimiteDeDudas else error("detalle interno")
    for modulo, funcion, ruta, cuerpo in (
        (servicios, "identificar", IDENTIFICAR, {"nombre": NOMBRE}),
        (servicios, "registrar_checada", CHECAR, _checada("x")),
        (dudas, "enviar_duda", DUDA, {**_checada("x"), "texto": "una duda"}),
    ):
        with patch.object(modulo, funcion, side_effect=falla):
            r = _post(cliente, ruta, cuerpo)
        assert (r.status_code, r.json()["error"]) == (estado, codigo)
        assert set(r.json()) <= {"error", "ahora", "minutos", "limite"}
        assert "detalle interno" not in r.content.decode()
    if error is dudas.LimiteDeDudas:
        assert r.json()["limite"] == 3


def test_limite_de_nombres_por_http(cliente: Client, empleado: Empleado) -> None:
    for _ in range(20):
        r = _post(cliente, IDENTIFICAR, {"nombre": "nadie"})
        assert (r.status_code, r.json()["error"]) == (422, "nombre_no_encontrado")
    r = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE})
    assert (r.status_code, r.json()["error"], r.json()["minutos"]) == (
        429,
        "demasiados_intentos",
        2,
    )
    assert Bitacora.objects.get(accion="ACCESO_BLOQUEADO").ip == "127.0.0.1"


@pytest.mark.parametrize("ruta", [IDENTIFICAR, CHECAR])
@pytest.mark.parametrize(
    "cuerpo",
    ["", "x", "[]", "null", "5", '"a"', "{}", "[" * 8000, '{"nombre": 5}', "\x00", "x" * 9000],
)
def test_cuerpo_invalido(cliente: Client, ruta: str, cuerpo: str) -> None:
    r = cliente.post(ruta, cuerpo, content_type="application/json")
    assert (r.status_code, r.json()["error"]) == (400, "peticion_invalida")


def test_cuerpo_demasiado_grande(cliente: Client, empleado: Empleado) -> None:
    r = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE, "relleno": "x" * 8192})
    assert r.status_code == 400
    assert _post(cliente, IDENTIFICAR, {"nombre": "x" * 201}).status_code == 400


def test_solo_json(cliente: Client, empleado: Empleado) -> None:
    for tipo in ("text/plain", "application/x-www-form-urlencoded"):
        cuerpo = json.dumps({"nombre": NOMBRE})
        assert cliente.post(IDENTIFICAR, cuerpo, content_type=tipo).status_code == 400


@pytest.mark.parametrize(
    "cambios",
    [
        {"tipo": "OTRA"},
        {"tipo": None},
        {"tipo": "entrada"},
        {"id_solicitud": "no-es-uuid"},
        {"id_solicitud": 5},
        {"ficha": 5},
        {"ficha": "x" * 301},
    ],
)
def test_checada_con_datos_invalidos(
    cliente: Client, empleado: Empleado, cambios: dict[str, Any]
) -> None:
    assert _post(cliente, CHECAR, {**_checada(_ficha(cliente)), **cambios}).status_code == 400
    assert not Checada.objects.exists()


@pytest.mark.parametrize("ruta", [IDENTIFICAR, CHECAR])
def test_sin_celular_sin_csrf_o_con_otro_metodo(
    activado: celulares.CelularActivado, admin: User, ruta: str
) -> None:
    assert _post(Client(), ruta, {}).status_code == 401
    estricto = Client(enforce_csrf_checks=True)
    estricto.cookies[COOKIE_CELULAR] = activado.token
    assert _post(estricto, ruta, {}).status_code == 403
    suelto = Client()
    suelto.cookies[COOKIE_CELULAR] = activado.token
    for metodo in ("get", "put", "patch", "delete"):
        assert getattr(suelto, metodo)(ruta).status_code == 405
    celulares.revocar(activado.dispositivo.pk, "Celular perdido", admin)
    assert _post(suelto, ruta, {}).status_code == 401


def test_el_token_csrf_de_la_pagina_sirve(
    activado: celulares.CelularActivado, empleado: Empleado
) -> None:
    c = Client(enforce_csrf_checks=True)
    c.cookies[COOKIE_CELULAR] = activado.token
    pagina = c.get("/celular/").content.decode()
    hallado = re.search(r'name="csrf-token" content="([^"]+)"', pagina)
    assert hallado is not None
    r = _post(c, IDENTIFICAR, {"nombre": NOMBRE}, headers={"X-CSRFToken": hallado.group(1)})
    assert r.status_code == 200


def test_paginas_sin_codigo_incrustado(cliente: Client, puesto: Puesto) -> None:
    """Listas para una CSP estricta (parte 6) y sin recursos externos."""
    Puesto.objects.filter(pk=puesto.pk).update(nombre="<script>alert(1)</script>")
    for pagina in (
        cliente.get("/celular/"),
        Client().get("/celular/activar/"),
        Client().get("/celular/sin-conexion/"),
    ):
        html = pagina.content.decode()
        assert pagina.status_code == 200
        assert "<style" not in html and " style=" not in html and " onclick=" not in html
        assert all(" src=" in s for s in re.findall(r"<script[^>]*>", html))
        assert "http://" not in html and "https://" not in html
        assert "Registro de asistencia y salida" in html
        assert "Servicios de Seguridad Privada y Limpieza" in html
    for archivo in ("celular/celular.css", "celular/celular.js"):
        assert finders.find(archivo)


def test_la_pagina_no_lleva_nombres_de_empleados(cliente: Client, empleado: Empleado) -> None:
    assert empleado.nombre_completo not in cliente.get("/celular/").content.decode()


def test_homonimo_por_http(cliente: Client, empleado: Empleado) -> None:
    Empleado.objects.create(
        nombre_completo="Uno Ficticia Persona",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=empleado.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    assert _post(cliente, IDENTIFICAR, {"nombre": NOMBRE}).json()["error"] == "homonimo"
