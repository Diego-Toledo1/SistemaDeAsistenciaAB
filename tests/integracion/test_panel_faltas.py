"""Panel, parte 7c: Registrar asistencia, marcar, quitar y deshacer falta (P-019, D-121)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.evaluacion import (
    AccionFalta,
    EstadoMomento,
    Incidencia,
)
from asistencia.panel import acciones, faltas, incidencias, views
from asistencia.personal.models import (
    AsignacionHorario,
    Empleado,
    Horario,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.personal.servicios import registrar_vacaciones
from asistencia.registros import faltas as servicio
from asistencia.registros.calculo import DiaEmpleado, evaluar_periodo
from asistencia.registros.correcciones import checadas_del_dia, version_del_dia
from asistencia.registros.models import Checada
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
LUNES = date(2026, 11, 23)
MARTES = date(2026, 11, 24)
MIERCOLES = date(2026, 11, 25)
JUEVES = date(2026, 11, 26)
DOMINGO = date(2026, 11, 22)
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún.
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)
MOTIVO = "El supervisor confirmó que no se presentó"


class _Reloj:
    @staticmethod
    def now() -> datetime:
        return AHORA


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    for modulo in (views, acciones, faltas, incidencias):
        monkeypatch.setattr(modulo, "timezone", _Reloj)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_faltas", is_staff=True)


@pytest.fixture
def otro_jefe(db: None) -> User:
    return User.objects.create_user(username="admin_faltas_dos", is_staff=True)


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
    """Falta el lunes; el martes llega tarde y come de más; hoy (miércoles) llegó a las 7."""
    e = _empleado(puesto, empresa, "Ana Faltas Ficticia")
    for tipo, h, m in [
        ("ENTRADA", 7, 40),
        ("SALIDA_COMIDA", 12, 0),
        ("REGRESO_COMIDA", 13, 30),
        ("SALIDA", 15, 0),
    ]:
        _checar(e, dispositivo, MARTES, tipo, h, m)
    _checar(e, dispositivo, MIERCOLES, "ENTRADA", 7, 0)
    return e


@pytest.fixture
def beto(puesto: Puesto, empresa: Empresa, dispositivo: Dispositivo) -> Empleado:
    """Hace el lunes completo, a tiempo."""
    e = _empleado(puesto, empresa, "Beto Faltas Ficticio")
    for tipo, h in [("ENTRADA", 7), ("SALIDA_COMIDA", 12), ("REGRESO_COMIDA", 13), ("SALIDA", 15)]:
        _checar(e, dispositivo, LUNES, tipo, h)
    return e


def _dia(e: Empleado, fecha: date) -> DiaEmpleado:
    return evaluar_periodo([e], fecha, fecha, AHORA)[e.pk][0]


def _ajustar(
    e: Empleado,
    fecha: date,
    accion: AccionFalta,
    autor: User,
    antes: str | None = None,
    motivo: str = MOTIVO,
) -> MovimientoEmpleado:
    """``antes``: lo que vio el administrador; por omisión, el día como está."""
    if antes is None:
        antes = servicio.version(servicio.ultimo_ajuste(e.pk, fecha))
    return servicio.ajustar_falta(e.pk, fecha, accion, antes, motivo, autor, AHORA, "10.0.0.1")


def _url(e: Empleado) -> str:
    return f"/panel/empleados/{e.pk}/falta/"


def _post(c: Client, e: Empleado, **cambios: str) -> Any:
    datos = {"fecha": "2026-11-23", "accion": "quitar", "antes": "", "motivo": MOTIVO}
    datos.update(cambios)
    return c.post(_url(e), datos)


def _ajustes(e: Empleado) -> list[str]:
    return list(
        MovimientoEmpleado.objects.filter(empleado=e, tipo__startswith="FALTA_")
        .order_by("creada_en")
        .values_list("tipo", flat=True)
    )


# --- Base: lo que calcula el sistema -----------------------------------------------


def test_datos_de_la_prueba(ana: Empleado) -> None:
    assert _dia(ana, LUNES).estado is EstadoMomento.FALTA
    r = _dia(ana, MARTES).resultado
    assert r is not None and {Incidencia.RETARDO, Incidencia.COMIDA_LARGA} <= r.incidencias


# --- Servicio ------------------------------------------------------------------------


def test_quitar_falta(ana: Empleado, jefe: User) -> None:
    m = _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    assert m.tipo == TipoMovimiento.FALTA_QUITADA and m.fecha == LUNES and m.motivo == MOTIVO
    d = _dia(ana, LUNES)
    assert d.estado is EstadoMomento.FALTA_QUITADA
    assert d.resultado is not None and Incidencia.FALTA not in d.resultado.incidencias
    assert not d.resultado.esperado
    b = Bitacora.objects.get(accion="FALTA_QUITADA")
    # Sin el motivo: puede traer datos personales.
    assert b.detalle == {"fecha": "2026-11-23"} and b.actor == jefe and b.ip == "10.0.0.1"
    assert b.objeto_id == str(ana.pk)


def test_marcar_falta_deja_solo_la_falta(ana: Empleado, jefe: User) -> None:
    _ajustar(ana, MARTES, AccionFalta.MARCAR, jefe)
    d = _dia(ana, MARTES)
    assert d.estado is EstadoMomento.FALTA
    assert d.resultado is not None and d.resultado.incidencias == {Incidencia.FALTA}
    assert len(d.resultado.checadas) == 4  # las checadas siguen
    assert Checada.objects.filter(empleado=ana, fecha_local=MARTES).count() == 4
    assert Bitacora.objects.filter(accion="FALTA_MARCADA").count() == 1


def test_marcar_falta_hoy(ana: Empleado, jefe: User) -> None:
    _ajustar(ana, MIERCOLES, AccionFalta.MARCAR, jefe)
    assert _dia(ana, MIERCOLES).estado is EstadoMomento.FALTA


def test_deshacer_vuelve_a_lo_que_dice_el_sistema(ana: Empleado, jefe: User) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    _ajustar(ana, LUNES, AccionFalta.DESHACER, jefe)
    assert _dia(ana, LUNES).estado is EstadoMomento.FALTA
    # Y se puede volver a ajustar; todo queda en el historial.
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    assert _dia(ana, LUNES).estado is EstadoMomento.FALTA_QUITADA
    assert _ajustes(ana) == ["FALTA_QUITADA", "FALTA_DESHECHA", "FALTA_QUITADA"]


def test_doble_envio_guarda_uno(ana: Empleado, jefe: User) -> None:
    """El segundo envío lleva lo que se vio antes del primero."""
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    with pytest.raises(servicio.FaltaYaGuardada):
        _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe, antes="")
    visto = servicio.version(servicio.ultimo_ajuste(ana.pk, LUNES))
    _ajustar(ana, LUNES, AccionFalta.DESHACER, jefe)
    with pytest.raises(servicio.FaltaYaGuardada):
        _ajustar(ana, LUNES, AccionFalta.DESHACER, jefe, antes=visto)
    assert _ajustes(ana) == ["FALTA_QUITADA", "FALTA_DESHECHA"]
    assert Bitacora.objects.filter(accion__startswith="FALTA_").count() == 2


def test_otro_administrador_en_medio(ana: Empleado, jefe: User, otro_jefe: User) -> None:
    """Los dos vieron el lunes como falta; el segundo ya no puede guardar sobre eso."""
    _ajustar(ana, LUNES, AccionFalta.QUITAR, otro_jefe)
    for accion in (AccionFalta.QUITAR, AccionFalta.MARCAR, AccionFalta.DESHACER):
        with pytest.raises(servicio.FaltaInvalida, match="cambió mientras lo veías"):
            _ajustar(ana, LUNES, accion, jefe, antes="")
    assert _ajustes(ana) == ["FALTA_QUITADA"]


def test_marcada_deshecha_y_marcada_otra_vez_no_se_confunde(
    ana: Empleado, jefe: User, otro_jefe: User
) -> None:
    """A vio la primera marca; B la deshizo y marcó otra: A no deshace la de B."""
    _ajustar(ana, MARTES, AccionFalta.MARCAR, otro_jefe)
    visto_por_a = servicio.version(servicio.ultimo_ajuste(ana.pk, MARTES))
    _ajustar(ana, MARTES, AccionFalta.DESHACER, otro_jefe)
    _ajustar(ana, MARTES, AccionFalta.MARCAR, otro_jefe, motivo="Otra razón distinta")
    with pytest.raises(servicio.FaltaInvalida, match="cambió mientras lo veías"):
        _ajustar(ana, MARTES, AccionFalta.DESHACER, jefe, antes=visto_por_a)
    assert _dia(ana, MARTES).estado is EstadoMomento.FALTA


@pytest.mark.parametrize(("minutos", "ya_guardado"), [(1, True), (3, False)])
def test_ventana_del_doble_envio(
    ana: Empleado, jefe: User, minutos: int, ya_guardado: bool
) -> None:
    """Pasados 2 minutos, el mismo envío ya no es un doble clic: el día cambió."""
    MovimientoEmpleado.objects.create(
        empleado=ana,
        tipo=TipoMovimiento.FALTA_QUITADA,
        fecha=LUNES,
        motivo=MOTIVO,
        autor=jefe,
        creada_en=AHORA - timedelta(minutes=minutos),
    )
    esperado = servicio.FaltaYaGuardada if ya_guardado else servicio.FaltaInvalida
    with pytest.raises(esperado) as ex:
        _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe, antes="")
    assert isinstance(ex.value, servicio.FaltaYaGuardada) is ya_guardado


@pytest.mark.parametrize("motivo", ["", "   ", "12345", "a b", "​​​", "x" * 201])
def test_motivo_invalido(ana: Empleado, jefe: User, motivo: str) -> None:
    with pytest.raises(servicio.FaltaInvalida) as ex:
        _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe, motivo=motivo)
    assert ex.value.campo == "motivo"
    assert _ajustes(ana) == [] and not Bitacora.objects.exists()


@pytest.mark.parametrize(
    ("fecha", "accion", "mensaje"),
    [
        (DOMINGO, AccionFalta.MARCAR, "descanso"),
        (JUEVES, AccionFalta.MARCAR, "todavía no empieza"),
        (MARTES, AccionFalta.QUITAR, "no es falta"),
        (MIERCOLES, AccionFalta.QUITAR, "no es falta"),
        (LUNES, AccionFalta.MARCAR, "ya cuenta ese día como falta"),
        (date(2026, 10, 30), AccionFalta.MARCAR, "fuera de su periodo"),
        (LUNES, AccionFalta.DESHACER, "no tiene una falta marcada ni quitada"),
    ],
)
def test_dias_que_no_admiten_la_accion(
    ana: Empleado, jefe: User, fecha: date, accion: AccionFalta, mensaje: str
) -> None:
    with pytest.raises(servicio.FaltaInvalida, match=mensaje):
        _ajustar(ana, fecha, accion, jefe)
    assert _ajustes(ana) == []


def test_hoy_sin_entrada_aun_no_es_falta(puesto: Puesto, empresa: Empresa, jefe: User) -> None:
    e = _empleado(puesto, empresa, "Ceci Faltas Ficticia")
    with pytest.raises(servicio.FaltaInvalida, match="todavía no termina"):
        _ajustar(e, MIERCOLES, AccionFalta.QUITAR, jefe)
    _ajustar(e, MIERCOLES, AccionFalta.MARCAR, jefe)  # marcarla sí se puede
    assert _dia(e, MIERCOLES).estado is EstadoMomento.FALTA


def test_vacaciones_y_baja(ana: Empleado, jefe: User) -> None:
    registrar_vacaciones(ana.pk, LUNES, LUNES, jefe)
    with pytest.raises(servicio.FaltaInvalida, match="vacaciones"):
        _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    Empleado.objects.filter(pk=ana.pk).update(fecha_baja=LUNES)
    with pytest.raises(servicio.FaltaInvalida, match="fuera de su periodo"):
        _ajustar(ana, MARTES, AccionFalta.MARCAR, jefe)


def test_dia_sin_horario(puesto: Puesto, empresa: Empresa, jefe: User) -> None:
    e = Empleado.objects.create(
        nombre_completo="Dora Sin Horario Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=date(2026, 11, 1),
    )
    with pytest.raises(servicio.FaltaInvalida, match="no se pudo calcular"):
        _ajustar(e, LUNES, AccionFalta.MARCAR, jefe)


def test_vacaciones_despues_de_marcar_mandan(ana: Empleado, jefe: User) -> None:
    """Si después se registran vacaciones, el día es de vacaciones; el ajuste se
    puede deshacer y queda en el historial."""
    _ajustar(ana, MARTES, AccionFalta.MARCAR, jefe)
    registrar_vacaciones(ana.pk, MARTES, MARTES, jefe)
    d = _dia(ana, MARTES)
    assert d.estado is EstadoMomento.VACACIONES and d.resultado is not None
    assert d.resultado.falta is None
    _ajustar(ana, MARTES, AccionFalta.DESHACER, jefe)


def test_quitada_y_despues_registra_su_entrada(
    ana: Empleado, jefe: User, dispositivo: Dispositivo
) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    _checar(ana, dispositivo, LUNES, "ENTRADA", 7, 5)
    d = _dia(ana, LUNES)
    assert d.estado is EstadoMomento.SALIDA_FALTANTE
    assert d.resultado is not None and d.resultado.falta is None
    # Solo se ofrece deshacer el ajuste que ya no cambia el día.
    with pytest.raises(servicio.FaltaInvalida, match="ya tiene un ajuste"):
        _ajustar(ana, LUNES, AccionFalta.MARCAR, jefe)
    _ajustar(ana, LUNES, AccionFalta.DESHACER, jefe)


def test_la_base_exige_fecha_y_motivo(ana: Empleado, jefe: User) -> None:
    for datos in ({"fecha": None, "motivo": MOTIVO}, {"fecha": LUNES, "motivo": ""}):
        with pytest.raises(IntegrityError), transaction.atomic():
            MovimientoEmpleado.objects.create(
                empleado=ana, tipo=TipoMovimiento.FALTA_MARCADA, autor=jefe, **datos
            )


def test_el_ajuste_es_de_esa_persona(ana: Empleado, beto: Empleado, jefe: User) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    assert _dia(beto, LUNES).estado is EstadoMomento.TERMINO
    dias = evaluar_periodo([ana, beto], LUNES, MARTES, AHORA)
    assert [d.estado for d in dias[ana.pk]] == [
        EstadoMomento.FALTA_QUITADA,
        EstadoMomento.TERMINO,
    ]


# --- Pantalla: acceso y validación ---------------------------------------------------


def test_exige_administrador(ana: Empleado) -> None:
    anonimo = Client()
    assert anonimo.get(f"{_url(ana)}?fecha=2026-11-23&accion=quitar").status_code == 404
    assert _post(anonimo, ana).status_code == 404
    assert _ajustes(ana) == []


@pytest.mark.parametrize(
    "consulta",
    [
        "fecha=2026-11-23&accion=QUITAR",
        "fecha=2026-11-23&accion=",
        "fecha=2026-11-23",
        "fecha=2026-13-01&accion=quitar",
        "fecha=23/11/2026&accion=quitar",
        "fecha=\uff12\uff10\uff12\uff16-11-23&accion=quitar",  # dígitos de ancho completo
        "fecha=2027-01-01&accion=marcar",
        "accion=quitar",
    ],
)
def test_datos_raros_en_la_direccion(cliente: Client, ana: Empleado, consulta: str) -> None:
    assert cliente.get(f"{_url(ana)}?{consulta}").status_code == 404


def test_persona_inexistente(cliente: Client) -> None:
    assert (
        cliente.get("/panel/empleados/999999/falta/?fecha=2026-11-23&accion=quitar").status_code
        == 404
    )


def test_la_pagina_muestra_el_dia(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(f"{_url(ana)}?fecha=2026-11-24&accion=marcar").content.decode()
    assert "Marcar falta" in html and ana.nombre_completo in html
    assert "Entrada tardía por 40 min." in html
    assert 'name="antes" value=""' in html and 'name="motivo"' in html


def test_si_no_se_puede_lo_explica(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(f"{_url(ana)}?fecha=2026-11-22&accion=marcar").content.decode()
    assert "Ese día es de descanso" in html and 'name="motivo"' not in html
    assert _post(cliente, ana, fecha="2026-11-22", accion="marcar").status_code == 200
    assert _ajustes(ana) == []


def test_guardar_desde_su_historial(cliente: Client, ana: Empleado) -> None:
    r = _post(cliente, ana)
    assert r.status_code == 302
    assert r["Location"] == f"/panel/empleados/{ana.pk}/?mes=2026-11"
    assert _ajustes(ana) == ["FALTA_QUITADA"]
    html = cliente.get(r["Location"]).content.decode()
    assert "Falta quitada: Ana Faltas Ficticia" in html


def test_regresa_a_asistencia_con_sus_filtros(cliente: Client, ana: Empleado) -> None:
    volver = "fecha=2026-11-23&estado=SIN_REGISTRAR&p=1&next=https://ejemplo.invalid&x=%0d%0a"
    r = _post(cliente, ana, origen="asistencia", volver=volver)
    destino = urlsplit(r["Location"])
    assert r.status_code == 302 and not destino.netloc
    assert destino.path == "/panel/asistencia/"
    assert parse_qs(destino.query) == {
        "fecha": ["2026-11-23"],
        "estado": ["SIN_REGISTRAR"],
        "p": ["1"],
    }


def test_doble_envio_en_la_pantalla(cliente: Client, ana: Empleado) -> None:
    assert _post(cliente, ana).status_code == 302
    r = _post(cliente, ana)
    assert r.status_code == 302
    html = cliente.get(r["Location"]).content.decode()
    assert "Eso ya estaba guardado." in html
    assert _ajustes(ana) == ["FALTA_QUITADA"]


@pytest.mark.parametrize("motivo", ["", "123456", "   "])
def test_motivo_invalido_en_la_pantalla(cliente: Client, ana: Empleado, motivo: str) -> None:
    r = _post(cliente, ana, motivo=motivo)
    assert r.status_code == 200 and 'role="alert"' in r.content.decode()
    assert _ajustes(ana) == []


@pytest.mark.parametrize("antes", ["XYZ", "marcada", "QUITADA "])
def test_antes_desconocido(cliente: Client, ana: Empleado, antes: str) -> None:
    r = _post(cliente, ana, antes=antes)
    assert r.status_code == 200 and "cambió mientras lo veías" in r.content.decode()
    assert _ajustes(ana) == []


def test_otro_administrador_en_medio_en_la_pantalla(
    cliente: Client, ana: Empleado, otro_jefe: User
) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, otro_jefe)
    r = _post(cliente, ana)
    html = r.content.decode()
    assert r.status_code == 200 and "cambió mientras lo veías" in html
    # La página ya muestra cómo quedó, con quién lo hizo, sin inventar el motivo.
    assert "admin_faltas_dos" in html and "Falta quitada" in html
    assert "ya tiene un ajuste (falta quitada)" in html
    assert "registró su entrada" not in html


def test_motivo_vacio_tambien_avisa_si_el_dia_cambio(
    cliente: Client, ana: Empleado, otro_jefe: User
) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, otro_jefe)
    html = _post(cliente, ana, accion="quitar", motivo="").content.decode()
    assert "cambió mientras lo veías" in html
    assert _ajustes(ana) == ["FALTA_QUITADA"]


def test_muchos_ajustes_no_esconden_un_alta(
    cliente: Client, ana: Empleado, jefe: User, puesto: Puesto, empresa: Empresa
) -> None:
    nuevo = _empleado(puesto, empresa, "Elena Alta Reciente Ficticia")
    MovimientoEmpleado.objects.create(
        empleado=nuevo, tipo=TipoMovimiento.ALTA, fecha=nuevo.fecha_alta, autor=jefe
    )
    for i in range(views.MAX_CAMBIOS + 1):
        MovimientoEmpleado.objects.create(
            empleado=ana,
            tipo=TipoMovimiento.FALTA_MARCADA if i % 2 else TipoMovimiento.FALTA_DESHECHA,
            fecha=LUNES,
            motivo=MOTIVO,
            autor=jefe,
        )
    inicio = cliente.get("/panel/").content.decode()
    assert nuevo.nombre_completo in inicio
    assert f"las {views.MAX_CAMBIOS} más recientes de {views.MAX_CAMBIOS + 1}" in inicio


def test_registro_manual_avisa_la_falta_marcada(cliente: Client, ana: Empleado, jefe: User) -> None:
    """Hoy entró a las 7; se le marcó falta. Registrar su comida no la quita: se avisa."""
    datos = {
        "empleado": acciones.etiqueta(
            Empleado.objects.select_related("puesto__servicio").get(pk=ana.pk)
        ),
        "fecha": "2026-11-25",
        "tipo": "SALIDA_COMIDA",
        "hora": "12:00",
        "puesto": str(ana.puesto_id),
        "ubicacion": "Caseta de la entrada principal",
        "motivo": "El celular no tenía batería",
    }
    aviso = "tiene una falta marcada: el registro no la quita"
    sin = cliente.post("/panel/manual/", {"paso": "revisar", **datos}).content.decode()
    assert "¿Guardar este registro?" in sin  # llegó a la confirmación
    assert aviso not in sin
    _ajustar(ana, MIERCOLES, AccionFalta.MARCAR, jefe)
    con = cliente.post("/panel/manual/", {"paso": "revisar", **datos}).content.decode()
    assert aviso in con and "accion=deshacer" in con
    version = version_del_dia(checadas_del_dia(ana, MIERCOLES))
    r = cliente.post(
        "/panel/manual/", {"paso": "guardar", "version": version, **datos}, follow=True
    )
    html = r.content.decode()
    assert "Registro manual guardado" in html and aviso in html
    assert _dia(ana, MIERCOLES).estado is EstadoMomento.FALTA


# --- Asistencia, Inicio, historial e Incidencias ---------------------------------------


def test_asistencia_dice_que_paso_y_ofrece_acciones(
    cliente: Client, ana: Empleado, beto: Empleado
) -> None:
    html = cliente.get("/panel/asistencia/?fecha=2026-11-23").content.decode()
    assert "Qué dice el sistema" in html and "Nunca registró su entrada." in html
    assert f"/panel/empleados/{ana.pk}/falta/?fecha=2026-11-23&amp;accion=quitar" in html
    assert f"/panel/empleados/{beto.pk}/falta/?fecha=2026-11-23&amp;accion=marcar" in html
    assert f"/panel/manual/?empleado={ana.pk}&amp;fecha=2026-11-23" in html
    assert "origen=asistencia&amp;volver=fecha%3D2026-11-23" in html


def test_filtro_sin_registrar(cliente: Client, ana: Empleado, beto: Empleado) -> None:
    html = cliente.get("/panel/asistencia/?fecha=2026-11-23&estado=SIN_REGISTRAR").content.decode()
    assert ana.nombre_completo in html and beto.nombre_completo not in html
    hoy = cliente.get("/panel/asistencia/?estado=SIN_REGISTRAR").content.decode()
    # Hoy Ana ya entró; Beto no ha llegado y ya pasó su hora.
    assert beto.nombre_completo in hoy and ana.nombre_completo not in hoy
    assert "No ha registrado su entrada: debía llegar a las 7:00 a.m. (hace 9 h)." in hoy


def test_asistencia_con_falta_quitada_y_marcada(
    cliente: Client, ana: Empleado, beto: Empleado, jefe: User
) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    _ajustar(beto, LUNES, AccionFalta.MARCAR, jefe)
    html = cliente.get("/panel/asistencia/?fecha=2026-11-23").content.decode()
    assert "Falta quitada por un administrador." in html
    assert "Falta marcada por un administrador." in html
    assert html.count("accion=deshacer") == 2
    faltas_ = cliente.get("/panel/asistencia/?fecha=2026-11-23&estado=FALTA").content.decode()
    assert beto.nombre_completo in faltas_ and ana.nombre_completo not in faltas_


def test_cambios_recientes_y_historial(cliente: Client, ana: Empleado, jefe: User) -> None:
    _ajustar(ana, LUNES, AccionFalta.QUITAR, jefe)
    inicio = cliente.get("/panel/").content.decode()
    assert "Falta quitada" in inicio and "del día 23/11/2026" in inicio
    ficha = cliente.get(f"/panel/empleados/{ana.pk}/?mes=2026-11").content.decode()
    assert "Falta quitada" in ficha and MOTIVO in ficha
    assert f"/panel/empleados/{ana.pk}/falta/?fecha=2026-11-23&amp;accion=deshacer" in ficha
    assert f"/panel/empleados/{ana.pk}/falta/?fecha=2026-11-24&amp;accion=marcar" in ficha


def test_marcada_hoy_sale_en_el_inicio(cliente: Client, ana: Empleado, jefe: User) -> None:
    antes = cliente.get("/panel/").content.decode()
    # La tira de "Personal en este momento" (sin fecha): solo si hay alguna.
    enlace = 'href="/panel/asistencia/?estado=FALTA"'
    assert enlace not in antes
    _ajustar(ana, MIERCOLES, AccionFalta.MARCAR, jefe)
    assert enlace in cliente.get("/panel/").content.decode()


def test_incidencias_cuenta_la_falta_marcada(cliente: Client, ana: Empleado, jefe: User) -> None:
    _ajustar(ana, MARTES, AccionFalta.MARCAR, jefe)
    html = cliente.get(
        "/panel/incidencias/?desde=2026-11-24&hasta=2026-11-24&incidencia=FALTA"
    ).content.decode()
    assert ana.nombre_completo in html
    retardos = cliente.get(
        "/panel/incidencias/?desde=2026-11-24&hasta=2026-11-24&incidencia=RETARDO"
    ).content.decode()
    assert ana.nombre_completo not in retardos
