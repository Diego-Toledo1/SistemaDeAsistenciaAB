"""Panel, parte 7a: Catálogos (D-105)."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos import servicios as s
from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos import servicios as celulares
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal.models import Empleado
from asistencia.registros.models import Checada
from asistencia.registros.servicios import identificar
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/catalogos/"
NUEVO = "/panel/catalogos/nuevo/"


def _cambiar(nivel: str, pk: int) -> str:
    return f"/panel/catalogos/{nivel}/{pk}/"


def _estado(nivel: str, pk: int) -> str:
    return f"/panel/catalogos/{nivel}/{pk}/estado/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_catalogos", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _crear(cliente: Client, nivel: str, nombre: str, padre: int | None = None, **mas: str) -> Any:
    datos = {"nivel": nivel, "nombre": nombre, **mas}
    if padre is not None:
        datos["padre"] = str(padre)
    return cliente.post(NUEVO, datos)


# --- Acceso -------------------------------------------------------------------


def test_solo_administradores(puesto: Puesto) -> None:
    anonimo = Client()
    for ruta in (
        LISTA,
        f"{NUEVO}?nivel=zona",
        _cambiar("puesto", puesto.pk),
        _estado("puesto", puesto.pk),
    ):
        assert anonimo.get(ruta).status_code == 404
    assert anonimo.post(NUEVO, {"nivel": "zona", "nombre": "Zona nueva"}).status_code == 404
    assert anonimo.post(_estado("puesto", puesto.pk), {"activo": "0"}).status_code == 404
    assert not Zona.objects.filter(nombre="Zona nueva").exists()
    puesto.refresh_from_db()
    assert puesto.activo


def test_sin_csrf_se_rechaza(jefe: User) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _crear(c, "zona", "Zona sin csrf").status_code == 403
    assert not Zona.objects.filter(nombre="Zona sin csrf").exists()


def test_menu_enlaza_catalogos(cliente: Client) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/catalogos/" aria-current="page"' in html


# --- Lista --------------------------------------------------------------------


def test_lista_muestra_el_arbol_con_cuentas(
    cliente: Client, puesto: Puesto, empleado: Empleado, dispositivo: Dispositivo
) -> None:
    html = cliente.get(LISTA).content.decode()
    for nombre in ("Zona ficticia", "Ciudad ficticia", "Servicio ficticio", puesto.nombre):
        assert nombre in html
    assert f'1 persona, <a href="/panel/celulares/?puesto={puesto.pk}">1 celular</a>' in html
    assert "Empresa ficticia" in html and "1 persona activa" in html


def test_inactivos_ocultos_por_omision(cliente: Client, puesto: Puesto, jefe: User) -> None:
    s.cambiar_estado(s.NIVELES["puesto"], puesto.pk, False, jefe)
    assert f'id="puesto-{puesto.pk}"' not in cliente.get(LISTA).content.decode()
    html = cliente.get(LISTA, {"inactivos": "1"}).content.decode()
    assert f'id="puesto-{puesto.pk}"' in html and "Inactivo" in html
    assert "Reactivar" in html


def test_filtro_por_zona(cliente: Client, puesto: Puesto) -> None:
    otra = Zona.objects.create(nombre="Zona otra ficticia")
    html = cliente.get(LISTA, {"zona": str(otra.pk)}).content.decode()
    assert "Zona otra ficticia" in html and "Ciudad ficticia" not in html


@pytest.mark.parametrize(
    "filtros",
    [
        {"zona": "abc"},
        {"zona": "-1"},
        {"zona": "²"},
        {"zona": "\uff11"},
        {"zona": "99999999"},
        {"zona": "1" * 40},
        {"inactivos": "x"},
    ],
)
def test_filtros_raros_no_rompen(cliente: Client, puesto: Puesto, filtros: dict[str, str]) -> None:
    assert cliente.get(LISTA, filtros).status_code == 200


def test_nombres_se_escapan(cliente: Client, puesto: Puesto, jefe: User) -> None:
    nombre = "<script>alert(1)</script> Caseta"
    s.cambiar(s.NIVELES["puesto"], puesto.pk, nombre, puesto.zona_horaria, jefe)
    html = cliente.get(LISTA).content.decode()
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html


def test_consultas_constantes(
    cliente: Client, puesto: Puesto, django_assert_max_num_queries: Any
) -> None:
    for n in range(25):
        Puesto.objects.create(
            servicio=puesto.servicio, nombre=f"Extra {n}", zona_horaria="America/Mexico_City"
        )
    with django_assert_max_num_queries(15):
        assert cliente.get(LISTA).status_code == 200


# --- Agregar --------------------------------------------------------------------


def test_agregar_toda_la_cadena(cliente: Client, jefe: User) -> None:
    r = _crear(cliente, "zona", "  Morelos  ")
    assert r.status_code == 302
    zona = Zona.objects.get(nombre="Morelos")
    assert urlsplit(r["Location"]).path == LISTA and f"zona-{zona.pk}" in r["Location"]
    _crear(cliente, "ciudad", "Cuernavaca", zona.pk)
    ciudad = Ciudad.objects.get(nombre="Cuernavaca", zona=zona)
    _crear(cliente, "servicio", "INEGI", ciudad.pk)
    servicio = Servicio.objects.get(nombre="INEGI", ciudad=ciudad)
    r = _crear(cliente, "puesto", "Caseta 1", servicio.pk, zona_horaria="America/Mexico_City")
    assert r.status_code == 302
    assert Puesto.objects.get(servicio=servicio).zona_horaria == "America/Mexico_City"
    _crear(cliente, "empresa", "Zabdi")
    assert Empresa.objects.filter(nombre="Zabdi").exists()
    creados = Bitacora.objects.filter(accion="CATALOGO_CREADO", actor=jefe)
    assert creados.count() == 5
    b = creados.get(objeto_tipo="Puesto")
    assert b.detalle == {
        "nivel": "puesto",
        "nombre": "Caseta 1",
        "padre": servicio.pk,
        "zona_horaria": "America/Mexico_City",
    }


def test_puesto_sugiere_la_zona_horaria_de_sus_hermanos(cliente: Client, puesto: Puesto) -> None:
    html = cliente.get(
        NUEVO, {"nivel": "puesto", "padre": str(puesto.servicio_id)}
    ).content.decode()
    assert f'value="{puesto.zona_horaria}" selected' in html
    assert "Zona ficticia \u203a Ciudad ficticia \u203a Servicio ficticio" in html


@pytest.mark.parametrize(
    ("nombre", "error"),
    [
        ("", "Escribe el nombre."),
        ("   ", "Escribe el nombre."),
        ("​​", "Escribe el nombre."),
        ("123", "El nombre necesita al menos una letra."),
        ("①②③", "El nombre necesita al menos una letra."),
        ("!!!", "El nombre necesita al menos una letra."),
        ("a" * 101, "El nombre debe tener a lo más 100 caracteres."),
    ],
)
def test_nombre_invalido(cliente: Client, nombre: str, error: str) -> None:
    r = _crear(cliente, "zona", nombre)
    assert r.status_code == 200
    html = r.content.decode()
    assert error in html and 'aria-invalid="true"' in html and 'role="alert"' in html
    assert not Zona.objects.exists()


def test_invisibles_y_nulos_se_quitan(cliente: Client) -> None:
    assert _crear(cliente, "zona", "Mor\x00elos‮").status_code == 302
    assert Zona.objects.get().nombre == "Morelos"


@pytest.mark.parametrize("repetido", ["Ciudad ficticia", "ciudad FICTICIA", "Ciudád ficticia"])
def test_no_se_repite_entre_hermanos(cliente: Client, puesto: Puesto, repetido: str) -> None:
    zona = puesto.servicio.ciudad.zona
    r = _crear(cliente, "ciudad", repetido, zona.pk)
    assert r.status_code == 200
    assert "Ya existe con ese nombre: Ciudad ficticia." in r.content.decode()
    assert Ciudad.objects.filter(zona=zona).count() == 1


def test_el_mismo_nombre_en_otro_padre_si(cliente: Client, puesto: Puesto) -> None:
    otra = Zona.objects.create(nombre="Zona otra ficticia")
    assert _crear(cliente, "ciudad", "Ciudad ficticia", otra.pk).status_code == 302


def test_doble_envio_guarda_uno(cliente: Client, puesto: Puesto) -> None:
    servicio = puesto.servicio
    datos = {"zona_horaria": "America/Cancun"}
    assert _crear(cliente, "puesto", "Caseta Sur", servicio.pk, **datos).status_code == 302
    r = _crear(cliente, "puesto", "Caseta Sur", servicio.pk, **datos)
    assert r.status_code == 302
    assert Puesto.objects.filter(nombre="Caseta Sur").count() == 1
    assert Bitacora.objects.filter(accion="CATALOGO_CREADO").count() == 1
    # Regresa al mismo lugar que el primer envío (con un doble clic se ve la segunda respuesta).
    nuevo = Puesto.objects.get(nombre="Caseta Sur")
    assert f"zona={servicio.ciudad.zona_id}" in r["Location"]
    assert r["Location"].endswith(f"#puesto-{nuevo.pk}")
    assert "Ya estaba guardado." in cliente.get(r["Location"]).content.decode()


def test_recrear_lo_recien_desactivado_no_es_doble_envio(cliente: Client, jefe: User) -> None:
    assert _crear(cliente, "zona", "Morelos").status_code == 302
    s.cambiar_estado(s.NIVELES["zona"], Zona.objects.get().pk, False, jefe)
    r = _crear(cliente, "zona", "Morelos")
    assert r.status_code == 200
    assert "Ya existe con ese nombre: Morelos (está inactivo; puedes reactivarlo)." in (
        r.content.decode()
    )


def test_error_de_nombre_va_en_el_nombre(cliente: Client, puesto: Puesto) -> None:
    html = _crear(cliente, "puesto", "", puesto.servicio_id).content.decode()
    assert 'id="id_nombre-e"' in html and 'id="id_zona_horaria-e"' not in html


def test_otro_administrador_con_el_mismo_nombre_es_error(cliente: Client, puesto: Puesto) -> None:
    otro = User.objects.create_user(username="otro_admin", is_staff=True)
    s.crear(s.NIVELES["zona"], None, "Morelos", "", otro)
    r = _crear(cliente, "zona", "Morelos")
    assert r.status_code == 200 and "Ya existe con ese nombre" in r.content.decode()


@pytest.mark.parametrize("zona", ["", "Europe/Madrid", "UTC", "<script>"])
def test_puesto_exige_zona_horaria_de_mexico(cliente: Client, puesto: Puesto, zona: str) -> None:
    r = _crear(cliente, "puesto", "Caseta nueva", puesto.servicio_id, zona_horaria=zona)
    assert r.status_code == 200
    html = r.content.decode()
    assert "Elige la zona horaria del puesto." in html
    assert 'id="id_zona_horaria-e"' in html
    assert not Puesto.objects.filter(nombre="Caseta nueva").exists()


@pytest.mark.parametrize(
    "datos",
    [
        {"nivel": "planeta", "nombre": "Tierra"},
        {"nivel": "", "nombre": "Nada"},
        {"nivel": "ciudad", "nombre": "Sin padre"},
        {"nivel": "ciudad", "nombre": "Padre falso", "padre": "99999999"},
        {"nivel": "ciudad", "nombre": "Padre raro", "padre": "-1"},
        {"nivel": "ciudad", "nombre": "Padre texto", "padre": "abc"},
        {"nivel": "ciudad", "nombre": "Padre superíndice", "padre": "²"},
    ],
)
def test_datos_manipulados_dan_404(cliente: Client, datos: dict[str, str]) -> None:
    assert cliente.post(NUEVO, datos).status_code == 404
    assert cliente.get(NUEVO, datos).status_code == 404
    assert not Ciudad.objects.exists()


def test_no_se_agrega_bajo_un_lugar_inactivo(cliente: Client, jefe: User) -> None:
    zona = Zona.objects.create(nombre="Zona apagada", activa=False)
    r = _crear(cliente, "ciudad", "Ciudad nueva", zona.pk)
    assert r.status_code == 200 and "lugar inactivo" in r.content.decode()
    assert not Ciudad.objects.exists()


# --- Cambiar ----------------------------------------------------------------------


def test_cambiar_nombre(cliente: Client, puesto: Puesto, jefe: User) -> None:
    r = cliente.post(_cambiar("puesto", puesto.pk), {"nombre": "Caseta Norte"})
    assert r.status_code == 302 and f"#puesto-{puesto.pk}" in r["Location"]
    puesto.refresh_from_db()
    assert puesto.nombre == "Caseta Norte"
    b = Bitacora.objects.get(accion="CATALOGO_CAMBIADO")
    assert b.detalle["antes"]["nombre"] != "Caseta Norte"
    assert b.detalle["despues"]["nombre"] == "Caseta Norte"
    # Otra vez lo mismo: no hay cambio ni otra entrada en la bitácora.
    r = cliente.post(_cambiar("puesto", puesto.pk), {"nombre": "Caseta Norte"})
    assert "No hubo cambios." in cliente.get(r["Location"]).content.decode()
    assert Bitacora.objects.filter(accion="CATALOGO_CAMBIADO").count() == 1


def test_cambiar_a_un_nombre_de_hermano_es_error(cliente: Client, puesto: Puesto) -> None:
    Puesto.objects.create(
        servicio=puesto.servicio, nombre="Caseta Norte", zona_horaria=puesto.zona_horaria
    )
    r = cliente.post(_cambiar("puesto", puesto.pk), {"nombre": "caseta norte"})
    assert r.status_code == 200 and "Ya existe con ese nombre" in r.content.decode()


def test_cambiar_solo_mayusculas_del_mismo_si(cliente: Client, empresa: Empresa) -> None:
    r = cliente.post(_cambiar("empresa", empresa.pk), {"nombre": "EMPRESA FICTICIA"})
    assert r.status_code == 302
    empresa.refresh_from_db()
    assert empresa.nombre == "EMPRESA FICTICIA"


def test_zona_horaria_se_cambia_sin_registros(cliente: Client, puesto: Puesto) -> None:
    datos = {"nombre": puesto.nombre, "zona_horaria": "America/Tijuana"}
    assert cliente.post(_cambiar("puesto", puesto.pk), datos).status_code == 302
    puesto.refresh_from_db()
    assert puesto.zona_horaria == "America/Tijuana"


def test_zona_horaria_fija_con_personas_aunque_cheque_en_otro_lado(
    cliente: Client, puesto: Puesto, empleado: Empleado
) -> None:
    # Sus días se calculan con la zona de su puesto, aunque cheque en otro celular.
    datos = {"nombre": puesto.nombre, "zona_horaria": "America/Tijuana"}
    r = cliente.post(_cambiar("puesto", puesto.pk), datos)
    assert r.status_code == 200
    html = r.content.decode()
    assert "Ya tiene personas o registros" in html
    puesto.refresh_from_db()
    assert puesto.zona_horaria != "America/Tijuana"


def test_zona_horaria_fija_con_registros(cliente: Client, puesto: Puesto, checada: Checada) -> None:
    antes = puesto.zona_horaria
    html = cliente.get(_cambiar("puesto", puesto.pk)).content.decode()
    assert "Ya tiene personas o registros: no se cambia." in html
    assert 'name="zona_horaria"' not in html and 'role="group"' in html
    datos = {"nombre": puesto.nombre, "zona_horaria": "America/Tijuana"}
    r = cliente.post(_cambiar("puesto", puesto.pk), datos)
    assert r.status_code == 200 and "su zona horaria no se cambia" in r.content.decode()
    puesto.refresh_from_db()
    assert puesto.zona_horaria == antes
    # Sin mandar la zona, el nombre sí se cambia.
    r = cliente.post(_cambiar("puesto", puesto.pk), {"nombre": "Caseta renombrada"})
    assert r.status_code == 302


@pytest.mark.parametrize("ruta", ["/panel/catalogos/planeta/1/", "/panel/catalogos/zona/99999999/"])
def test_cambiar_algo_que_no_existe(cliente: Client, ruta: str) -> None:
    assert cliente.get(ruta).status_code == 404
    assert cliente.post(ruta, {"nombre": "x"}).status_code == 404


# --- Desactivar y reactivar ---------------------------------------------------------


def test_desactivar_puesto_detiene_su_celular(
    cliente: Client, puesto: Puesto, empleado: Empleado, jefe: User
) -> None:
    generado = celulares.generar_codigo(puesto, jefe)
    activado = celulares.activar(generado.codigo)
    assert celulares.celular_de_token(activado.token) is not None
    html = cliente.get(_estado("puesto", puesto.pk)).content.decode()
    assert "1 celular</b> de este puesto deja de checar" in html
    assert "1 persona</b> sigue asignada" in html
    r = cliente.post(_estado("puesto", puesto.pk), {"activo": "0"})
    assert r.status_code == 302 and "inactivos=1" in r["Location"]
    assert celulares.celular_de_token(activado.token) is None
    assert Bitacora.objects.filter(accion="CATALOGO_DESACTIVADO").count() == 1
    # Doble envío: no se repite.
    r = cliente.post(_estado("puesto", puesto.pk), {"activo": "0"})
    assert "Ya estaba así." in cliente.get(r["Location"]).content.decode()
    assert Bitacora.objects.filter(accion="CATALOGO_DESACTIVADO").count() == 1
    # Reactivar devuelve el celular.
    assert cliente.post(_estado("puesto", puesto.pk), {"activo": "1"}).status_code == 302
    assert celulares.celular_de_token(activado.token) is not None


def test_no_se_desactiva_con_hijos_activos(cliente: Client, puesto: Puesto) -> None:
    servicio = puesto.servicio
    html = cliente.get(_estado("servicio", servicio.pk)).content.decode()
    assert "Tiene 1 puesto activo: primero desactiva ese puesto." in html
    assert "disabled" in html
    r = cliente.post(_estado("servicio", servicio.pk), {"activo": "0"})
    assert r.status_code == 200 and "primero desactiva ese puesto" in r.content.decode()
    servicio.refresh_from_db()
    assert servicio.activo


def test_varios_hijos_activos(puesto: Puesto, jefe: User) -> None:
    Ciudad.objects.create(zona=puesto.servicio.ciudad.zona, nombre="Otra ciudad")
    with pytest.raises(s.CatalogoInvalido, match="Tiene 2 ciudades activas: primero desactiva"):
        s.cambiar_estado(s.NIVELES["zona"], puesto.servicio.ciudad.zona_id, False, jefe)


def test_aviso_con_el_genero_del_padre(puesto: Puesto, jefe: User) -> None:
    ciudad = puesto.servicio.ciudad
    for nivel, pk in (("puesto", puesto.pk), ("servicio", puesto.servicio_id)):
        s.cambiar_estado(s.NIVELES[nivel], pk, False, jefe)
    s.cambiar_estado(s.NIVELES["ciudad"], ciudad.pk, False, jefe)
    s.cambiar_estado(s.NIVELES["zona"], ciudad.zona_id, False, jefe)
    with pytest.raises(s.CatalogoInvalido, match="Zona ficticia, que está inactiva:"):
        s.cambiar_estado(s.NIVELES["ciudad"], ciudad.pk, True, jefe)
    with pytest.raises(s.CatalogoInvalido, match="Ciudad ficticia, que está inactiva:"):
        s.cambiar_estado(s.NIVELES["servicio"], puesto.servicio_id, True, jefe)


def test_no_se_reactiva_con_el_padre_inactivo(puesto: Puesto, jefe: User) -> None:
    servicio = puesto.servicio
    s.cambiar_estado(s.NIVELES["puesto"], puesto.pk, False, jefe)
    s.cambiar_estado(s.NIVELES["servicio"], servicio.pk, False, jefe)
    with pytest.raises(s.CatalogoInvalido, match="primero reactiva ese lugar"):
        s.cambiar_estado(s.NIVELES["puesto"], puesto.pk, True, jefe)
    s.cambiar_estado(s.NIVELES["servicio"], servicio.pk, True, jefe)
    assert s.cambiar_estado(s.NIVELES["puesto"], puesto.pk, True, jefe)


def test_desactivar_empresa_no_detiene_a_su_gente(
    cliente: Client, empresa: Empresa, empleado: Empleado, dispositivo: Dispositivo
) -> None:
    html = cliente.get(_estado("empresa", empresa.pk)).content.decode()
    assert "1 persona</b> de esta empresa sigue checando igual" in html
    assert cliente.post(_estado("empresa", empresa.pk), {"activo": "0"}).status_code == 302
    empresa.refresh_from_db()
    assert not empresa.activa
    # Y de verdad sigue checando: el celular la reconoce.
    identificada = identificar(dispositivo, empleado.nombre_completo)
    assert identificada.nombre == empleado.nombre_completo
    assert identificada.empresa == "Empresa ficticia" and identificada.siguiente is not None


@pytest.mark.parametrize("valor", ["", "2", "si", "true"])
def test_estado_con_valor_raro_da_404(cliente: Client, puesto: Puesto, valor: str) -> None:
    assert cliente.post(_estado("puesto", puesto.pk), {"activo": valor}).status_code == 404
    puesto.refresh_from_db()
    assert puesto.activo


def test_solo_get_y_post(cliente: Client, puesto: Puesto) -> None:
    assert cliente.post(LISTA).status_code == 405
    assert cliente.put(_estado("puesto", puesto.pk)).status_code == 405


def test_nada_va_a_los_logs(
    cliente: Client, puesto: Puesto, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    _crear(cliente, "zona", "123")
    _crear(cliente, "zona", "Morelos")
    _crear(cliente, "zona", "Morelos")
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
