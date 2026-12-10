"""Panel, parte 5c: lista de incidencias y "Marcar revisada"."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from typing import Any
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto, Servicio
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.evaluacion import Incidencia
from asistencia.panel import acciones, incidencias, views
from asistencia.personal.models import AsignacionHorario, Empleado, Horario
from asistencia.registros import incidencias as servicio
from asistencia.registros.calculo import evaluar_periodo
from asistencia.registros.models import INCIDENCIAS_REVISABLES, Checada, RevisionIncidencia
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
LUNES = date(2026, 11, 23)
MARTES = date(2026, 11, 24)
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún.
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)
LISTA = "/panel/incidencias/"
REVISAR = "/panel/incidencias/revisar/"


class _Reloj:
    @staticmethod
    def now() -> datetime:
        return AHORA


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    for modulo in (views, acciones, incidencias):
        monkeypatch.setattr(modulo, "timezone", _Reloj)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_incidencias", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _empleado(puesto: Puesto, empresa: Empresa, nombre: str) -> Empleado:
    e = Empleado.objects.create(
        nombre_completo=nombre,
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=date(2026, 11, 1),
        telefono="0001234567",
    )
    horario = Horario.objects.create(
        nombre=f"Siete {uuid.uuid4().hex[:8]}", hora_entrada=time(7), duracion_min=480
    )
    AsignacionHorario.objects.create(empleado=e, horario=horario, vigente_desde=date(2026, 11, 1))
    return e


def _checar(
    e: Empleado, dispositivo: Dispositivo, dia: date, tipo: str, h: int, m: int = 0
) -> None:
    Checada.objects.create(
        empleado=e,
        dispositivo=dispositivo,
        puesto=e.puesto,
        fuera_de_puesto=False,
        zona_horaria="America/Cancun",
        tipo=tipo,
        registrada_en=datetime.combine(dia, time(h, m), tzinfo=CANCUN),
        fecha_local=dia,
        id_solicitud=uuid.uuid4(),
    )


@pytest.fixture
def ana(puesto: Puesto, empresa: Empresa, dispositivo: Dispositivo) -> Empleado:
    """Falta el lunes; el martes llega tarde y hace la jornada completa."""
    e = _empleado(puesto, empresa, "Ana Incidencia Ficticia")
    for tipo, h, m in [
        ("ENTRADA", 7, 30),
        ("SALIDA_COMIDA", 12, 0),
        ("REGRESO_COMIDA", 13, 0),
        ("SALIDA", 15, 0),
    ]:
        _checar(e, dispositivo, MARTES, tipo, h, m)
    return e


def _incidencias(e: Empleado, dia: date) -> frozenset[Incidencia]:
    r = evaluar_periodo([e], dia, dia, AHORA)[e.pk][0].resultado
    return frozenset() if r is None else r.incidencias


def _revisar(cliente: Client, e: Empleado, **cambios: str) -> Any:
    datos = {
        "empleado": str(e.pk),
        "fecha": "2026-11-23",
        "incidencia": "FALTA",
        "comentario": "Se habló con ella, estaba enferma",
        "volver": "incidencia=FALTA&revision=pendiente",
    }
    datos.update(cambios)
    return cliente.post(REVISAR, datos)


# Base de las pruebas: lo que el cálculo marca.


def test_datos_de_la_prueba(ana: Empleado) -> None:
    assert Incidencia.FALTA in _incidencias(ana, LUNES)
    assert Incidencia.RETARDO in _incidencias(ana, MARTES)


def test_la_lista_de_la_base_coincide_con_el_dominio() -> None:
    assert sorted(INCIDENCIAS_REVISABLES) == sorted(i.value for i in Incidencia)


# Acceso


def test_exige_administrador(jefe: User, ana: Empleado) -> None:
    for ruta in (LISTA, f"{REVISAR}?empleado={ana.pk}&fecha=2026-11-23&incidencia=FALTA"):
        assert Client().get(ruta).status_code == 404
    assert Client().post(REVISAR, {"empleado": ana.pk}).status_code == 404
    parcial = Client()
    parcial.force_login(jefe)
    assert parcial.get(LISTA).status_code == 302
    assert not RevisionIncidencia.objects.exists()


def test_exige_csrf(jefe: User, ana: Empleado) -> None:
    estricto = cliente_verificado(jefe)
    estricto.handler.enforce_csrf_checks = True
    assert _revisar(estricto, ana).status_code == 403
    assert not RevisionIncidencia.objects.exists()


def test_lista_no_acepta_post(cliente: Client) -> None:
    assert cliente.post(LISTA).status_code == 405


# Lista


def test_menu_habilitado(cliente: Client) -> None:
    assert f'href="{LISTA}"' in cliente.get("/panel/").content.decode()


def test_lista_por_omision(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(LISTA).content.decode()
    assert "Ana Incidencia Ficticia" in html
    assert "Falta" in html and "Retardo" in html
    assert "Del 19 nov al 25 nov" in html
    assert "Marcar revisada" in html


@pytest.mark.parametrize(
    ("params", "esta", "no_esta"),
    [
        ({"incidencia": "FALTA"}, "23/11/2026", "24/11/2026"),
        ({"incidencia": "RETARDO"}, "24/11/2026", "23/11/2026"),
        ({"desde": "2026-11-24", "hasta": "2026-11-24"}, "24/11/2026", "23/11/2026"),
    ],
)
def test_filtros(
    cliente: Client, ana: Empleado, params: dict[str, str], esta: str, no_esta: str
) -> None:
    html = cliente.get(LISTA, params).content.decode()
    tabla = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert esta in tabla and no_esta not in tabla


def test_filtro_por_lugar_y_nombre(
    cliente: Client, ana: Empleado, puesto: Puesto, empresa: Empresa
) -> None:
    otro_servicio = Servicio.objects.create(ciudad=puesto.servicio.ciudad, nombre="Otro servicio")
    otro = _empleado(
        Puesto.objects.create(servicio=otro_servicio, nombre="P2", zona_horaria="America/Cancun"),
        empresa,
        "Beto Incidencia Ficticio",
    )
    html = cliente.get(LISTA, {"servicio": otro_servicio.pk}).content.decode()
    assert "Beto Incidencia" in html and "Ana Incidencia" not in html
    html = cliente.get(LISTA, {"nombre": "ana"}).content.decode()
    assert "Ana Incidencia" in html and "Beto Incidencia" not in html
    assert otro.pk  # usado


def test_filtro_revision(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana)
    pend = cliente.get(LISTA, {"revision": "pendiente"}).content.decode().split("<tbody>")[1]
    rev = cliente.get(LISTA, {"revision": "revisada"}).content.decode().split("<tbody>")[1]
    assert "23/11/2026" not in pend.split("</tbody>")[0]
    assert "23/11/2026" in rev.split("</tbody>")[0]
    assert "Se habló con ella, estaba enferma" in rev and "admin_incidencias" in rev


@pytest.mark.parametrize(
    ("params", "aviso"),
    [
        ({"desde": "2026-01-01", "hasta": "2026-11-25"}, "a lo más 31 días"),
        ({"desde": "2026-11-25", "hasta": "2026-11-20"}, "estaban al revés"),
        ({"desde": "abc"}, "no se pudo usar"),
        ({"hasta": "2026-02-30"}, "no se pudo usar"),
        ({"hasta": "2099-01-01"}, "no se pudo usar"),
        ({"desde": "1999-01-01"}, "no se pudo usar"),
        ({"desde": "20261120"}, "no se pudo usar"),
    ],
)
def test_fechas_raras(cliente: Client, ana: Empleado, params: dict[str, str], aviso: str) -> None:
    r = cliente.get(LISTA, params)
    assert r.status_code == 200 and aviso in r.content.decode()


@pytest.mark.parametrize(
    "params",
    [
        {"incidencia": "INVENTADA"},
        {"incidencia": "falta"},
        {"revision": "1"},
        {"servicio": "abc"},
        {"empresa": "-1"},
        {"zona": "99999999999"},
        {"nombre": "<script>alert(1)</script>"},
        {"nombre": "' OR 1=1 --"},
        {"p": "999"},
        {"p": "abc"},
    ],
)
def test_parametros_raros_no_rompen(cliente: Client, ana: Empleado, params: dict[str, str]) -> None:
    r = cliente.get(LISTA, params)
    assert r.status_code == 200 and "<script>alert" not in r.content.decode()


# Marcar revisada


def test_pantalla_de_revisar(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(
        REVISAR, {"empleado": str(ana.pk), "fecha": "2026-11-23", "incidencia": "FALTA"}
    ).content.decode()
    assert "Marcar incidencia revisada" in html and "Ana Incidencia Ficticia" in html
    assert "Lunes 23 de noviembre" in html and 'name="comentario"' in html


def test_marcar_revisada(cliente: Client, ana: Empleado, jefe: User) -> None:
    antes = _incidencias(ana, LUNES)
    r = _revisar(cliente, ana)
    assert r.status_code == 302
    destino = urlsplit(r["Location"])
    assert destino.path == LISTA
    assert parse_qs(destino.query) == {"incidencia": ["FALTA"], "revision": ["pendiente"]}
    rev = RevisionIncidencia.objects.get()
    assert (rev.empleado_id, rev.fecha, rev.incidencia, rev.autor) == (ana.pk, LUNES, "FALTA", jefe)
    assert rev.comentario == "Se habló con ella, estaba enferma"
    bit = Bitacora.objects.get(accion="INCIDENCIA_REVISADA")
    assert bit.detalle == {"empleado": ana.pk, "fecha": "2026-11-23", "incidencia": "FALTA"}
    assert "enferma" not in str(bit.detalle)
    # Revisar no cambia el cálculo ni las checadas.
    assert _incidencias(ana, LUNES) == antes
    html = cliente.get(LISTA, {"incidencia": "FALTA"}, follow=True).content.decode()
    assert "Revisada" in html


def test_aviso_de_exito(cliente: Client, ana: Empleado) -> None:
    datos = {
        "empleado": str(ana.pk),
        "fecha": "2026-11-23",
        "incidencia": "FALTA",
        "comentario": "Revisado con el supervisor",
    }
    html = cliente.post(REVISAR, datos, follow=True).content.decode()
    assert "Incidencia revisada: Falta de Ana Incidencia Ficticia" in html


def test_doble_envio_guarda_una(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana)
    r = cliente.post(
        REVISAR,
        {
            "empleado": ana.pk,
            "fecha": "2026-11-23",
            "incidencia": "FALTA",
            "comentario": "Otra vez",
        },
        follow=True,
    )
    assert "ya estaba revisada" in r.content.decode()
    assert RevisionIncidencia.objects.count() == 1
    assert Bitacora.objects.filter(accion="INCIDENCIA_REVISADA").count() == 1


def test_revisada_ya_no_ofrece_el_formulario(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana)
    html = cliente.get(
        REVISAR, {"empleado": str(ana.pk), "fecha": "2026-11-23", "incidencia": "FALTA"}
    ).content.decode()
    assert "Ya está revisada" in html and 'name="comentario"' not in html


def test_incidencia_que_no_existe_ese_dia(cliente: Client, ana: Empleado) -> None:
    # El lunes no hay retardo (no llegó); el martes no hay falta.
    for fecha, inc in (("2026-11-23", "RETARDO"), ("2026-11-24", "FALTA")):
        html = _revisar(cliente, ana, fecha=fecha, incidencia=inc).content.decode()
        assert "ya no aparece en ese día" in html
    assert not RevisionIncidencia.objects.exists()


def test_incidencia_corregida_ya_no_se_revisa(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo
) -> None:
    # Se repone la jornada del lunes: la falta desaparece de la lista y de la pantalla.
    for tipo, h in [("ENTRADA", 7), ("SALIDA_COMIDA", 12), ("REGRESO_COMIDA", 13), ("SALIDA", 15)]:
        _checar(ana, dispositivo, LUNES, tipo, h)
    html = cliente.get(
        REVISAR, {"empleado": str(ana.pk), "fecha": "2026-11-23", "incidencia": "FALTA"}
    ).content.decode()
    assert "ya no aparece en ese día" in html and 'name="comentario"' not in html
    tabla = cliente.get(LISTA, {"incidencia": "FALTA"}).content.decode()
    assert "23/11/2026" not in tabla.split("<tbody>")[-1]


# Anomalías en la revisión (pedidas por el usuario).


@pytest.mark.parametrize(
    ("comentario", "mensaje"),
    [
        ("", "Escribe un comentario con al menos una palabra."),
        ("     ", "Escribe un comentario con al menos una palabra."),
        ("123", "Escribe un comentario con al menos una palabra."),
        ("12345 678", "Escribe un comentario con al menos una palabra."),
        ("...", "Escribe un comentario con al menos una palabra."),
        ("o k", "Escribe un comentario con al menos una palabra."),
        ("___", "Escribe un comentario con al menos una palabra."),
        ("​​​", "Escribe un comentario con al menos una palabra."),
        ("palabra " * 30, "a lo más 200 caracteres"),
    ],
)
def test_comentario_invalido(cliente: Client, ana: Empleado, comentario: str, mensaje: str) -> None:
    r = _revisar(cliente, ana, comentario=comentario)
    assert r.status_code == 200 and mensaje in r.content.decode()
    assert not RevisionIncidencia.objects.exists()


def test_comentario_con_numeros_y_letras(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana, comentario="  Llamada   3 veces, sin   respuesta ")
    assert RevisionIncidencia.objects.get().comentario == "Llamada 3 veces, sin respuesta"


def test_comentario_se_escapa(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana, comentario="<script>alert(1)</script> revisado")
    html = cliente.get(LISTA, {"revision": "revisada"}).content.decode()
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html


@pytest.mark.parametrize(
    "cambio",
    [
        {"empleado": "abc"},
        {"empleado": "-1"},
        {"empleado": "99999999999"},
        {"empleado": "999999"},
        {"empleado": "²"},
        {"empleado": ""},
        {"fecha": "2026-13-01"},
        {"fecha": "23/11/2026"},
        {"fecha": "2099-01-01"},
        {"fecha": "1999-01-01"},
        {"fecha": ""},
        {"incidencia": "INVENTADA"},
        {"incidencia": "falta"},
        {"incidencia": ""},
    ],
)
def test_datos_manipulados_dan_404(cliente: Client, ana: Empleado, cambio: dict[str, str]) -> None:
    assert _revisar(cliente, ana, **cambio).status_code == 404
    datos = {"empleado": str(ana.pk), "fecha": "2026-11-23", "incidencia": "FALTA", **cambio}
    assert cliente.get(REVISAR, datos).status_code == 404
    assert not RevisionIncidencia.objects.exists()


@pytest.mark.parametrize(
    "volver",
    [
        "https://ejemplo.invalid/",
        "//ejemplo.invalid",
        "javascript:alert(1)",
        "next=https://ejemplo.invalid&incidencia=FALTA",
        "%0d%0aSet-Cookie:x=1",
        "x" * 5000,
    ],
)
def test_volver_no_sale_del_panel(cliente: Client, ana: Empleado, volver: str) -> None:
    r = _revisar(cliente, ana, volver=volver)
    destino = urlsplit(r["Location"])
    assert r.status_code == 302 and not destino.netloc and destino.path == LISTA
    assert "next" not in destino.query and "\n" not in r["Location"]


def test_campos_de_mas_se_ignoran(cliente: Client, ana: Empleado, jefe: User) -> None:
    otro = User.objects.create_user(username="otro_incidencias", is_staff=True)
    _revisar(cliente, ana, autor=str(otro.pk), creada_en="2000-01-01T00:00:00Z")
    rev = RevisionIncidencia.objects.get()
    assert rev.autor == jefe and rev.creada_en.year == 2026


def test_dos_incidencias_del_mismo_dia_se_revisan_aparte(cliente: Client, ana: Empleado) -> None:
    incid = sorted(i.value for i in _incidencias(ana, MARTES))
    assert len(incid) >= 1
    for i in incid:
        _revisar(cliente, ana, fecha="2026-11-24", incidencia=i, comentario=f"Revisado {i}")
    assert RevisionIncidencia.objects.filter(fecha=MARTES).count() == len(incid)


# Base de datos


def test_revision_es_de_solo_insercion(ana: Empleado, jefe: User) -> None:
    rev = servicio.marcar_revisada(ana.pk, LUNES, "FALTA", "Revisado ficticio", jefe, AHORA)
    rev.comentario = "Cambiado"
    with pytest.raises(RegistroInmutable):
        rev.save()
    with pytest.raises(RegistroInmutable):
        rev.delete()
    with pytest.raises(RegistroInmutable):
        RevisionIncidencia.objects.all().update(comentario="x")


@pytest.mark.parametrize(
    "datos",
    [
        {"incidencia": "INVENTADA", "comentario": "Revisado"},
        {"incidencia": "FALTA", "comentario": "  "},
        {"incidencia": "FALTA", "comentario": "a b"},
    ],
)
def test_la_base_rechaza_revisiones_mal_formadas(
    ana: Empleado, jefe: User, datos: dict[str, str]
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        RevisionIncidencia.objects.create(empleado=ana, fecha=LUNES, autor=jefe, **datos)


def test_la_base_impide_dos_revisiones(ana: Empleado, jefe: User) -> None:
    RevisionIncidencia.objects.create(
        empleado=ana, fecha=LUNES, incidencia="FALTA", comentario="Uno", autor=jefe
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        RevisionIncidencia.objects.create(
            empleado=ana, fecha=LUNES, incidencia="FALTA", comentario="Dos", autor=jefe
        )


# Inicio


def test_inicio_enlaza_a_incidencias(cliente: Client, ana: Empleado) -> None:
    html = cliente.get("/panel/").content.decode()
    assert f"{LISTA}?incidencia=FALTA&amp;servicio={ana.puesto.servicio_id}&amp;desde=" in html
    assert f"{LISTA}?incidencia=RETARDO&amp;desde=" in html


# Hallazgos de la revisión independiente de la 5c.


def test_cuentas_respetan_el_filtro_de_incidencia(cliente: Client, ana: Empleado) -> None:
    dias = {"desde": "2026-11-23", "hasta": "2026-11-24"}
    todas = cliente.get(LISTA, dias).content.decode()
    solo_falta = cliente.get(LISTA, {"incidencia": "FALTA", **dias}).content.decode()
    assert "1 pendiente y 0 revisadas" in solo_falta
    assert "1 pendiente y" not in todas  # hay más de una (falta y retardo)
    _revisar(cliente, ana)
    html = cliente.get(
        LISTA, {"incidencia": "FALTA", "revision": "pendiente", **dias}
    ).content.decode()
    assert "0 pendientes y 1 revisada" in html


def test_solo_desde_se_respeta(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(LISTA, {"desde": "2026-06-01"}).content.decode()
    assert "Del 1 jun al 1 jul" in html and "a lo más" not in html
    html = cliente.get(LISTA, {"desde": "2026-11-20"}).content.decode()
    assert "Del 20 nov al 25 nov" in html


def test_avisos_se_juntan(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(LISTA, {"desde": "2026-11-25", "hasta": "2026-01-01"}).content.decode()
    assert "estaban al revés" in html and "a lo más 31 días" in html
    # Con "hasta" inválido, el periodo corre desde "desde" y se avisa.
    html = cliente.get(LISTA, {"desde": "2026-11-20", "hasta": "abc"}).content.decode()
    assert "no se pudo usar" in html and "Del 20 nov al 25 nov" in html


def test_ya_no_existe_se_dice_una_vez(cliente: Client, ana: Empleado) -> None:
    html = _revisar(cliente, ana, fecha="2026-11-24", incidencia="FALTA").content.decode()
    assert html.count("ya no aparece en ese día") == 1


def test_ya_revisada_gana_al_comentario_malo(cliente: Client, ana: Empleado) -> None:
    _revisar(cliente, ana)
    r = cliente.post(
        REVISAR,
        {"empleado": str(ana.pk), "fecha": "2026-11-23", "incidencia": "FALTA", "comentario": "1"},
        follow=True,
    )
    html = r.content.decode()
    assert "ya estaba revisada" in html and "Escribe un comentario" not in html


def test_error_ligado_al_campo(cliente: Client, ana: Empleado) -> None:
    html = _revisar(cliente, ana, comentario="123").content.decode()
    assert 'aria-describedby="id_comentario-e id_comentario-pista"' in html
    assert 'id="id_comentario-e"' in html and 'aria-invalid="true"' in html


def test_checada_despues_de_la_baja_aparece(
    cliente: Client, ana: Empleado, puesto: Puesto, empresa: Empresa, dispositivo: Dispositivo
) -> None:
    beto = _empleado(puesto, empresa, "Beto Baja Ficticio")
    Empleado.objects.filter(pk=beto.pk).update(fecha_baja=date(2026, 11, 10))
    _checar(beto, dispositivo, MARTES, "ENTRADA", 7)
    html = cliente.get(
        LISTA, {"desde": "2026-11-20", "hasta": "2026-11-25", "incidencia": "FUERA_DEL_PERIODO"}
    ).content.decode()
    assert "Beto Baja Ficticio" in html and "24/11/2026" in html


def test_incidencia_del_dia_en_curso(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo
) -> None:
    hoy = date(2026, 11, 25)
    _checar(ana, dispositivo, hoy, "ENTRADA", 7, 40)
    html = cliente.get(LISTA, {"incidencia": "RETARDO"}).content.decode()
    assert "25/11/2026" in html.split("<tbody>")[1]
    r = _revisar(cliente, ana, fecha="2026-11-25", incidencia="RETARDO")
    assert r.status_code == 302 and RevisionIncidencia.objects.filter(fecha=hoy).exists()


def test_inicio_cuenta_igual_que_la_lista(cliente: Client, ana: Empleado) -> None:
    import re

    inicio = cliente.get("/panel/").content.decode()
    m = re.search(r'href="(/panel/incidencias/\?revision=pendiente)">(\d+)</a>', inicio)
    assert m is not None
    lista = cliente.get(m[1].replace("&amp;", "&")).content.decode()
    assert f"{m[2]} pendiente" in lista
    # La barra de faltas por servicio coincide con el total de la lista enlazada.
    m = re.search(r'href="(/panel/incidencias/\?incidencia=FALTA[^"]+)"', inicio)
    assert m is not None
    enlace = m[1].replace("&amp;", "&")
    lista = cliente.get(enlace).content.decode()
    tramo = inicio.split(m[1], 1)[1][:400]
    n = re.search(r">(\d+)<", tramo)
    assert n is not None and f"{n[1]} pendiente" in lista


def test_consultas_constantes(
    cliente: Client,
    ana: Empleado,
    puesto: Puesto,
    empresa: Empresa,
    django_assert_max_num_queries: Any,
) -> None:
    def contar() -> int:
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as c:
            assert cliente.get(LISTA).status_code == 200
        return len(c)

    pocas = contar()
    for n in range(10):
        _empleado(puesto, empresa, f"Persona {n} Ficticia Consultas")
    assert contar() <= pocas + 2  # no crece por persona ni por renglón
