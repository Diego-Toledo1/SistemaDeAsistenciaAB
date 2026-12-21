"""Panel, parte 6c: Mensajes y "Marcar atendido" (D-073, D-101)."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal.models import Empleado
from asistencia.registros import mensajes as servicio
from asistencia.registros.models import AtencionMensaje, MensajeDuda
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/mensajes/"
ATENDER = "/panel/mensajes/atender/"
INICIO = "/panel/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_mensajes", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _persona(puesto: Puesto, empresa: Empresa, nombre: str, telefono: str = "") -> Empleado:
    return Empleado.objects.create(
        nombre_completo=nombre,
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
        telefono=telefono,
    )


def _duda(
    e: Empleado,
    dispositivo: Dispositivo,
    texto: str = "No llegó mi relevo",
    cuando: datetime = datetime(2026, 11, 25, 15, 30, tzinfo=UTC),  # 10:30 a.m. en Cancún
) -> MensajeDuda:
    return MensajeDuda.objects.create(
        empleado=e,
        dispositivo=dispositivo,
        puesto=e.puesto,
        zona_horaria="America/Cancun",
        enviado_en=cuando,
        fecha_local=cuando.date(),
        texto=texto,
        id_solicitud=uuid.uuid4(),
    )


@pytest.fixture
def ana(puesto: Puesto, empresa: Empresa) -> Empleado:
    return _persona(puesto, empresa, "Ana Mensaje Ficticia", "5512345678")


@pytest.fixture
def duda(ana: Empleado, dispositivo: Dispositivo) -> MensajeDuda:
    return _duda(ana, dispositivo)


def _atender(cliente: Client, m: MensajeDuda, **cambios: str) -> Any:
    datos = {
        "mensaje": str(m.pk),
        "comentario": "Se le llamó; era por su horario",
        "volver": "estado=sin_atender",
    }
    datos.update(cambios)
    return cliente.post(ATENDER, datos)


# --- Acceso -------------------------------------------------------------------


def test_solo_administradores(duda: MensajeDuda) -> None:
    for ruta in (LISTA, f"{ATENDER}?mensaje={duda.pk}"):
        assert Client().get(ruta).status_code == 404
    assert Client().post(ATENDER, {"mensaje": str(duda.pk)}).status_code == 404
    assert not AtencionMensaje.objects.exists()


def test_menu_ya_no_dice_proximamente(cliente: Client) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/mensajes/" aria-current="page"' in html


# --- Lista --------------------------------------------------------------------


def test_lista_muestra_lo_necesario_para_llamar(cliente: Client, duda: MensajeDuda) -> None:
    html = cliente.get(LISTA).content.decode()
    assert "Ana Mensaje Ficticia" in html
    assert "No llegó mi relevo" in html
    assert 'href="tel:5512345678"' in html
    # Hora del puesto desde donde se envió (Cancún), no la del centro.
    assert "10:30 a.m." in html
    assert "Sin atender" in html and "Marcar atendido" in html
    assert "1 sin atender y 0 atendidos" in html


def test_sin_telefono(cliente: Client, puesto: Puesto, empresa: Empresa, dispositivo: Any) -> None:
    _duda(_persona(puesto, empresa, "Beto Sin Telefono"), dispositivo)
    assert "sin registrar" in cliente.get(LISTA).content.decode()


def test_el_texto_se_escapa(cliente: Client, ana: Empleado, dispositivo: Dispositivo) -> None:
    _duda(ana, dispositivo, "<script>alert(1)</script> ayuda")
    html = cliente.get(LISTA).content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; ayuda" in html


def test_sin_atender_primero(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo, jefe: User
) -> None:
    _duda(ana, dispositivo, "Duda vieja sin atender", datetime(2026, 1, 5, 15, tzinfo=UTC))
    reciente = _duda(ana, dispositivo, "Duda reciente atendida")
    servicio.marcar_atendido(reciente.pk, "Se le llamó ese día", jefe)
    html = cliente.get(LISTA).content.decode()
    # Una sin atender no se esconde por ser vieja: no hay periodo por omisión.
    assert html.index("Duda vieja sin atender") < html.index("Duda reciente atendida")


def test_atendidas_de_la_mas_reciente_a_la_mas_vieja(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo, jefe: User
) -> None:
    # Se atienden al revés de como llegaron: el orden sigue siendo por envío.
    vieja = _duda(ana, dispositivo, "Atendida de enero", datetime(2026, 1, 5, 15, tzinfo=UTC))
    nueva = _duda(ana, dispositivo, "Atendida de noviembre")
    servicio.marcar_atendido(vieja.pk, "Se le llamó en enero", jefe)
    servicio.marcar_atendido(nueva.pk, "Se le llamó en noviembre", jefe)
    for estado in ("", "atendido"):
        html = cliente.get(LISTA, {"estado": estado}).content.decode()
        assert html.index("Atendida de noviembre") < html.index("Atendida de enero"), estado


def test_filtros_y_cuentas(
    cliente: Client, ana: Empleado, puesto: Puesto, dispositivo: Dispositivo, jefe: User
) -> None:
    otra_empresa = Empresa.objects.create(nombre="Otra empresa ficticia")
    beto = _persona(puesto, otra_empresa, "Beto Otro Ficticio")
    a1 = _duda(ana, dispositivo, "Primera de Ana")
    _duda(ana, dispositivo, "Segunda de Ana", datetime(2026, 11, 20, 15, tzinfo=UTC))
    _duda(beto, dispositivo, "La de Beto")
    servicio.marcar_atendido(a1.pk, "Se le llamó a Ana", jefe)

    def ver(**filtros: str) -> str:
        return str(cliente.get(LISTA, filtros).content.decode())

    html = ver(estado="sin_atender")
    assert "Segunda de Ana" in html and "La de Beto" in html and "Primera de Ana" not in html
    assert "2 sin atender y 1 atendido." in html  # las cuentas no dependen del estado
    html = ver(estado="atendido")
    assert "Primera de Ana" in html and "Se le llamó a Ana" in html and "La de Beto" not in html
    html = ver(nombre="beto")
    assert "La de Beto" in html and "Ana" not in html.split("Lista de mensajes")[1]
    assert "1 sin atender y 0 atendidos" in html
    cliente.post("/panel/empresa/", {"empresa": otra_empresa.pk})  # selector de arriba (D-161)
    html = ver()
    assert "La de Beto" in html and "Segunda de Ana" not in html
    cliente.post("/panel/empresa/", {"empresa": "todas"})
    html = ver(desde="2026-11-19", hasta="2026-11-21")
    assert "Segunda de Ana" in html and "La de Beto" not in html
    html = ver(desde="2026-11-21", hasta="2026-11-19")  # al revés
    assert "Segunda de Ana" in html and "al revés" in html


@pytest.mark.parametrize(
    "filtros",
    [
        {"estado": "<script>"},
        {"estado": "1"},
        {"desde": "no-es-fecha"},
        {"desde": "2026-02-30"},
        {"hasta": "9999-12-31"},
        {"empresa": "abc"},
        {"empresa": "-1"},
        {"nombre": "x" * 5000},
        {"p": "999"},
        {"p": "-1"},
    ],
)
def test_filtros_raros_no_rompen(
    cliente: Client, duda: MensajeDuda, filtros: dict[str, str]
) -> None:
    assert cliente.get(LISTA, filtros).status_code == 200


def test_sin_mensajes(cliente: Client) -> None:
    html = cliente.get(LISTA).content.decode()
    assert "Cuando alguien envíe una duda desde el celular, aparecerá aquí." in html


def test_consultas_constantes(
    cliente: Client,
    ana: Empleado,
    dispositivo: Dispositivo,
    django_assert_max_num_queries: Any,
) -> None:
    for n in range(30):
        _duda(ana, dispositivo, f"Duda número {n}")
    with django_assert_max_num_queries(15):
        assert cliente.get(LISTA).status_code == 200


# --- Menú e Inicio ------------------------------------------------------------


def test_cuenta_en_menu_e_inicio(
    cliente: Client, duda: MensajeDuda, ana: Empleado, dispositivo: Dispositivo, jefe: User
) -> None:
    _duda(ana, dispositivo, "Otra duda")
    html = cliente.get(INICIO).content.decode()
    assert '2<span class="vo"> sin atender</span>' in html
    assert "Mensajes sin atender" in html
    assert "/panel/mensajes/?estado=sin_atender" in html
    servicio.marcar_atendido(duda.pk, "Se le llamó", jefe)
    html = cliente.get(LISTA).content.decode()
    assert '1<span class="vo"> sin atender</span>' in html


def test_sin_pendientes_no_hay_cuenta(cliente: Client, duda: MensajeDuda, jefe: User) -> None:
    servicio.marcar_atendido(duda.pk, "Se le llamó", jefe)
    assert '<span class="vo"> sin atender</span>' not in cliente.get(LISTA).content.decode()


# --- Marcar atendido ------------------------------------------------------------


def test_pantalla_de_atender(cliente: Client, duda: MensajeDuda) -> None:
    html = cliente.get(ATENDER, {"mensaje": str(duda.pk), "volver": "estado=sin_atender"})
    texto = html.content.decode()
    assert "No llegó mi relevo" in texto and 'href="tel:5512345678"' in texto
    assert "Qué se resolvió" in texto
    assert 'href="/panel/mensajes/?estado=sin_atender"' in texto


def test_marcar_atendido(cliente: Client, duda: MensajeDuda, jefe: User) -> None:
    r = _atender(cliente, duda, comentario="  Se le llamó;\n era por su horario  ")
    assert r.status_code == 302
    assert r["Location"] == "/panel/mensajes/?estado=sin_atender"
    a = AtencionMensaje.objects.get()
    assert (a.mensaje_id, a.autor, a.comentario) == (
        duda.pk,
        jefe,
        "Se le llamó; era por su horario",
    )
    b = Bitacora.objects.get(accion="MENSAJE_ATENDIDO")
    assert b.actor == jefe and b.objeto_id == str(duda.pk)
    # Ni el texto de la duda ni el comentario van a la bitácora.
    assert "relevo" not in str(b.detalle) and "horario" not in str(b.detalle)
    texto = cliente.get(r["Location"]).content.decode()
    assert "Mensaje de Ana Mensaje Ficticia atendido." in texto


def test_doble_envio_guarda_uno(cliente: Client, duda: MensajeDuda) -> None:
    assert _atender(cliente, duda).status_code == 302
    r = _atender(cliente, duda, comentario="Otro comentario distinto")
    assert r.status_code == 302
    assert AtencionMensaje.objects.count() == 1
    assert Bitacora.objects.filter(accion="MENSAJE_ATENDIDO").count() == 1
    assert "Ese mensaje ya estaba atendido." in cliente.get(r["Location"]).content.decode()
    # Ya atendido: la pantalla lo dice y no ofrece el formulario.
    texto = cliente.get(ATENDER, {"mensaje": str(duda.pk)}).content.decode()
    assert "Ya está atendido" in texto and 'name="comentario"' not in texto


@pytest.mark.parametrize(
    "comentario",
    [
        "",
        "   ",
        "123 456",
        "!!! ???",
        "ok",
        "①②③",
        "\u200b\u200b\u200b",
        "\x00\x00\x00",
        "\u202e\u202e\u202e",
        "palabra " * 40,
    ],
)
def test_comentario_que_no_dice_nada(cliente: Client, duda: MensajeDuda, comentario: str) -> None:
    r = _atender(cliente, duda, comentario=comentario)
    assert r.status_code == 200
    texto = r.content.decode()
    assert 'aria-invalid="true"' in texto and 'role="alert"' in texto
    assert not AtencionMensaje.objects.exists()


@pytest.mark.parametrize(
    "cambio",
    [
        {"mensaje": "no-es-uuid"},
        {"mensaje": ""},
        {"mensaje": str(uuid.UUID(int=0))},
        {"mensaje": "1"},
    ],
)
def test_datos_manipulados_dan_404(
    cliente: Client, duda: MensajeDuda, cambio: dict[str, str]
) -> None:
    assert _atender(cliente, duda, **cambio).status_code == 404
    assert cliente.get(ATENDER, cambio).status_code == 404
    assert not AtencionMensaje.objects.exists()


@pytest.mark.parametrize(
    "volver",
    [
        "https://ejemplo.invalid/",
        "//ejemplo.invalid",
        "estado=x&siguiente=https://x.invalid",
        "a" * 5000,
    ],
)
def test_volver_no_sale_del_panel(cliente: Client, duda: MensajeDuda, volver: str) -> None:
    r = _atender(cliente, duda, volver=volver)
    assert r.status_code == 302
    destino = urlsplit(r["Location"])
    assert destino.path == "/panel/mensajes/" and not destino.netloc
    assert set(parse_qs(destino.query)) <= {"estado", "desde", "hasta", "nombre", "p"}


def test_solo_get_y_post(cliente: Client, duda: MensajeDuda) -> None:
    assert cliente.put(ATENDER).status_code == 405
    assert cliente.post(LISTA).status_code == 405


def test_sin_csrf_se_rechaza(jefe: User, duda: MensajeDuda) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _atender(c, duda).status_code == 403
    assert not AtencionMensaje.objects.exists()


# --- Base de datos ----------------------------------------------------------------


def test_atencion_inmutable_y_unica(duda: MensajeDuda, jefe: User) -> None:
    a = servicio.marcar_atendido(duda.pk, "Se le llamó", jefe)
    with pytest.raises(RegistroInmutable):
        a.save()
    with pytest.raises(RegistroInmutable):
        a.delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        AtencionMensaje.objects.create(mensaje=duda, comentario="Otra vez", autor=jefe)


@pytest.mark.parametrize("comentario", ["", "  ", "ab"])
def test_la_base_exige_comentario(duda: MensajeDuda, jefe: User, comentario: str) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        AtencionMensaje.objects.create(mensaje=duda, comentario=comentario, autor=jefe)


def test_invisibles_se_quitan(cliente: Client, duda: MensajeDuda) -> None:
    # Un carácter nulo no llega a PostgreSQL (daba error 500) y el control
    # bidireccional no altera cómo se ve el comentario en la lista.
    r = _atender(cliente, duda, comentario="Se le\x00 llamó\u202e al celular\u200b")
    assert r.status_code == 302
    assert AtencionMensaje.objects.get().comentario == "Se le llamó al celular"


def test_el_comentario_no_va_a_los_logs(
    cliente: Client, duda: MensajeDuda, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    _atender(cliente, duda, comentario="Le preocupa su salud mental")
    _atender(cliente, duda, comentario="Le preocupa su salud mental")
    assert "salud mental" not in caplog.text
    assert "relevo" not in caplog.text
