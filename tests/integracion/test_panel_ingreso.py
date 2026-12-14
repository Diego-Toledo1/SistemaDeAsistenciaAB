"""Panel: corregir la fecha de ingreso (D-155)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.evaluacion import EstadoMomento, SituacionDia
from asistencia.dominio.periodos import TipoPeriodo, periodo_de
from asistencia.personal import empleados as servicio
from asistencia.personal.models import (
    AsignacionHorario,
    AsignacionPuesto,
    Empleado,
    Horario,
    MovimientoEmpleado,
    Vacaciones,
)
from asistencia.registros.calculo import evaluar_periodo
from asistencia.registros.models import Checada
from asistencia.reportes import contenido as c
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

ALTA = date(2026, 1, 1)
ATRAS = date(2025, 12, 22)  # lunes: 10 días antes
ADELANTE = date(2026, 1, 10)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_ingreso", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def con_historial(empleado: Empleado, horario: Horario) -> Empleado:
    """Como la deja el alta: puesto y horario desde su ingreso."""
    AsignacionPuesto.objects.create(empleado=empleado, puesto=empleado.puesto, vigente_desde=ALTA)
    AsignacionHorario.objects.create(empleado=empleado, horario=horario, vigente_desde=ALTA)
    return empleado


def _url(e: Empleado | int) -> str:
    return f"/panel/empleados/{e if isinstance(e, int) else e.pk}/ingreso/"


def _enviar(
    c: Client,
    e: Empleado,
    fecha: date | str,
    paso: str = "guardar",
    motivo: str = "Se capturó mal en el alta",
    version: str | None = None,
) -> Any:
    datos = {"fecha": str(fecha), "motivo": motivo, "paso": paso}
    datos["version"] = ALTA.isoformat() if version is None else version
    return c.post(_url(e), datos)


def _errores(r: Any) -> str:
    assert r.status_code == 200
    html: str = r.content.decode()
    assert 'role="alert"' in html
    return html


def _checar(e: Empleado, disp: Dispositivo, fecha: date) -> Checada:
    zona = ZoneInfo(e.puesto.zona_horaria)
    return Checada.objects.create(
        empleado=e,
        dispositivo=disp,
        puesto=e.puesto,
        fuera_de_puesto=False,
        zona_horaria=str(zona),
        tipo="ENTRADA",
        registrada_en=datetime.combine(fecha, time(7, 0), tzinfo=zona),
        fecha_local=fecha,
        id_solicitud=uuid.uuid4(),
    )


def _sin_cambios(e: Empleado) -> None:
    e.refresh_from_db()
    assert e.fecha_alta == ALTA
    assert not MovimientoEmpleado.objects.filter(tipo="CAMBIO_INGRESO").exists()
    assert not Bitacora.objects.filter(accion="EMPLEADO_INGRESO").exists()


# --- Acceso ---------------------------------------------------------------------


def test_solo_administradores(empleado: Empleado) -> None:
    anonimo = Client()
    assert anonimo.get(_url(empleado)).status_code == 404
    assert _enviar(anonimo, empleado, ATRAS).status_code == 404
    _sin_cambios(empleado)


def test_sin_csrf_se_rechaza(jefe: User, empleado: Empleado) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _enviar(c, empleado, ATRAS).status_code == 403
    _sin_cambios(empleado)


def test_persona_inexistente(cliente: Client) -> None:
    assert cliente.get(_url(999999)).status_code == 404


def test_la_ficha_lleva_a_corregir(cliente: Client, empleado: Empleado) -> None:
    html = cliente.get(f"/panel/empleados/{empleado.pk}/").content.decode()
    assert _url(empleado) in html
    html = cliente.get(_url(empleado)).content.decode()
    assert "01/01/2026" in html and 'name="fecha"' in html


# --- Hacia atrás ------------------------------------------------------------------


def test_revisar_no_guarda_y_dice_que_cambia(cliente: Client, con_historial: Empleado) -> None:
    r = _enviar(cliente, con_historial, ATRAS, paso="revisar")
    html = r.content.decode()
    assert r.status_code == 200 and "¿Guardar esta fecha de ingreso?" in html
    assert "10 días" in html and "Matutino" in html and "contarán como asistencia" in html
    _sin_cambios(con_historial)


def test_hacia_atras_extiende_puesto_y_horario(
    cliente: Client, con_historial: Empleado, jefe: User, horario: Horario
) -> None:
    r = _enviar(cliente, con_historial, ATRAS, motivo="  Entró   el lunes 22 ")
    assert r.status_code == 302 and r["Location"] == f"/panel/empleados/{con_historial.pk}/"
    con_historial.refresh_from_db()
    assert con_historial.fecha_alta == ATRAS
    # Se agrega, no se edita: las del alta siguen igual.
    puestos = list(AsignacionPuesto.objects.filter(empleado=con_historial))
    assert sorted(a.vigente_desde for a in puestos) == [ATRAS, ALTA]
    assert {a.puesto_id for a in puestos} == {con_historial.puesto_id}
    horarios = list(AsignacionHorario.objects.filter(empleado=con_historial))
    assert sorted(a.vigente_desde for a in horarios) == [ATRAS, ALTA]
    assert {a.horario_id for a in horarios} == {horario.pk}
    m = MovimientoEmpleado.objects.get(tipo="CAMBIO_INGRESO")
    assert (m.fecha, m.motivo, m.autor) == (ATRAS, "Entró el lunes 22", jefe)
    assert m.fecha_anterior == ALTA
    b = Bitacora.objects.get(accion="EMPLEADO_INGRESO")
    assert b.detalle == {"antes": "2026-01-01", "despues": "2025-12-22"}
    assert "lunes" not in str(b.detalle)
    assert "Fecha de ingreso corregida" in cliente.get(r["Location"]).content.decode()


def test_los_dias_agregados_se_calculan(
    cliente: Client, empleado: Empleado, horario: Horario
) -> None:
    # Dentro de las reglas iniciales (valen desde el 01/01/2026).
    alta, lunes = date(2026, 3, 2), date(2026, 2, 23)
    empleado.fecha_alta = alta
    empleado.save()
    AsignacionPuesto.objects.create(empleado=empleado, puesto=empleado.puesto, vigente_desde=alta)
    AsignacionHorario.objects.create(empleado=empleado, horario=horario, vigente_desde=alta)
    antes = evaluar_periodo([empleado], lunes, lunes)[empleado.pk][0]
    assert antes.resultado is not None
    assert antes.resultado.situacion == SituacionDia.NO_APLICA
    assert _enviar(cliente, empleado, lunes, version=alta.isoformat()).status_code == 302
    e = Empleado.objects.select_related("puesto").get(pk=empleado.pk)
    dia = evaluar_periodo([e], lunes, lunes)[e.pk][0]
    assert dia.error is None and dia.resultado is not None
    assert dia.resultado.situacion == SituacionDia.CERRADO and dia.resultado.esperado
    assert not dia.resultado.checadas
    # D-157: sin checadas, asistencia por corrección de ingreso; nunca falta.
    assert dia.resultado.por_ingreso and dia.resultado.asistio
    assert not dia.resultado.incidencias
    assert dia.estado == EstadoMomento.POR_INGRESO
    # El domingo sigue siendo descanso.
    domingo = evaluar_periodo([e], date(2026, 3, 1), date(2026, 3, 1))[e.pk][0]
    assert domingo.estado == EstadoMomento.DESCANSO
    # El día del ingreso anterior en adelante se calcula como siempre: falta.
    alta_dia = evaluar_periodo([e], alta, alta)[e.pk][0]
    assert alta_dia.estado == EstadoMomento.FALTA
    ficha = cliente.get(f"/panel/empleados/{e.pk}/?mes=2026-02").content.decode()
    assert "Por corrección de ingreso" in ficha and ">Falta<" not in ficha


def test_reporte_dice_de_donde_sale_la_asistencia(
    cliente: Client, empleado: Empleado, horario: Horario
) -> None:
    alta, lunes = date(2026, 3, 2), date(2026, 2, 23)
    empleado.fecha_alta = alta
    empleado.save()
    AsignacionPuesto.objects.create(empleado=empleado, puesto=empleado.puesto, vigente_desde=alta)
    AsignacionHorario.objects.create(empleado=empleado, horario=horario, vigente_desde=alta)
    _enviar(cliente, empleado, lunes, version=alta.isoformat())
    alcance = c.alcance_de(c.Nivel.SERVICIO, empleado.puesto.servicio_id)
    assert alcance is not None
    ahora = datetime(2026, 3, 10, 12, tzinfo=ZoneInfo("America/Mexico_City"))
    reporte = c.armar(empleado.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, lunes), ahora)
    dia = next(d for d in reporte.personas[0].dias if d.fecha == lunes)
    assert (dia.entrada, dia.comida, dia.salida) == (
        "Según horario",
        "Sí, según horario",
        "Según horario",
    )
    assert not dia.con_incidencias
    assert any("corrección de la fecha de ingreso" in o for o in dia.observaciones)
    assert reporte.resumen.faltas == 0 and reporte.resumen.asistencias == 6


def test_hacia_adelante_despues_de_atras_solo_quedan_los_activos(
    cliente: Client, empleado: Empleado, horario: Horario
) -> None:
    alta = date(2026, 3, 2)
    empleado.fecha_alta = alta
    empleado.save()
    AsignacionPuesto.objects.create(empleado=empleado, puesto=empleado.puesto, vigente_desde=alta)
    AsignacionHorario.objects.create(empleado=empleado, horario=horario, vigente_desde=alta)
    _enviar(cliente, empleado, date(2026, 2, 16), version=alta.isoformat())
    _enviar(cliente, empleado, date(2026, 2, 23), version="2026-02-16")
    e = Empleado.objects.select_related("puesto").get(pk=empleado.pk)
    estados = [d.estado for d in evaluar_periodo([e], date(2026, 2, 16), date(2026, 2, 28))[e.pk]]
    assert estados[:7] == [EstadoMomento.NO_APLICA] * 7
    assert estados[7:] == [EstadoMomento.POR_INGRESO] * 6


def test_checadas_antes_del_ingreso_pasan_a_contar(
    cliente: Client, con_historial: Empleado, dispositivo: Dispositivo
) -> None:
    _checar(con_historial, dispositivo, date(2025, 12, 29))
    html = _enviar(cliente, con_historial, ATRAS, paso="revisar").content.decode()
    assert "Tiene checadas en 1 de esos días" in html


def test_hacia_atras_sin_horario_quedan_sin_calcular(cliente: Client, empleado: Empleado) -> None:
    AsignacionPuesto.objects.create(empleado=empleado, puesto=empleado.puesto, vigente_desde=ALTA)
    html = _enviar(cliente, empleado, ATRAS, paso="revisar").content.decode()
    assert "sin horario" in html and "quedarán sin calcular" in html
    assert _enviar(cliente, empleado, ATRAS).status_code == 302
    assert not AsignacionHorario.objects.filter(empleado=empleado).exists()


def test_hacia_atras_con_puesto_cambiado_usa_el_de_su_ingreso(
    cliente: Client, con_historial: Empleado, jefe: User, puesto: Puesto
) -> None:
    otro = Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto 2", zona_horaria="America/Tijuana"
    )
    servicio.cambiar_puesto(con_historial.pk, otro.pk, date(2026, 2, 1), "Cambio de turno", jefe)
    _enviar(cliente, con_historial, ATRAS)
    nueva = AsignacionPuesto.objects.get(empleado=con_historial, vigente_desde=ATRAS)
    assert nueva.puesto_id == puesto.pk
    con_historial.refresh_from_db()
    assert con_historial.puesto_id == otro.pk  # el actual no cambia


# --- Hacia adelante -----------------------------------------------------------------


def test_hacia_adelante_sin_registros(cliente: Client, con_historial: Empleado) -> None:
    html = _enviar(cliente, con_historial, ADELANTE, paso="revisar").content.decode()
    assert "Dejan de contar" in html and "9 días" in html
    assert _enviar(cliente, con_historial, ADELANTE).status_code == 302
    con_historial.refresh_from_db()
    assert con_historial.fecha_alta == ADELANTE
    assert AsignacionPuesto.objects.filter(empleado=con_historial).count() == 1
    assert AsignacionHorario.objects.filter(empleado=con_historial).count() == 1


def test_hacia_adelante_con_checadas_no_se_permite(
    cliente: Client, con_historial: Empleado, dispositivo: Dispositivo
) -> None:
    _checar(con_historial, dispositivo, date(2026, 1, 5))
    for paso in ("revisar", "guardar"):
        html = _errores(_enviar(cliente, con_historial, ADELANTE, paso=paso))
        assert "tiene registros desde el 05/01/2026" in html.lower()
    _sin_cambios(con_historial)
    assert Checada.objects.count() == 1  # nunca se borra


def test_hacia_adelante_con_registro_del_mismo_dia_anterior_si(
    cliente: Client, con_historial: Empleado, dispositivo: Dispositivo
) -> None:
    # Una checada el día de la fecha nueva no estorba: ese día ya cuenta.
    _checar(con_historial, dispositivo, ADELANTE)
    assert _enviar(cliente, con_historial, ADELANTE).status_code == 302


def test_hacia_adelante_con_vacaciones(
    cliente: Client, con_historial: Empleado, jefe: User
) -> None:
    Vacaciones.objects.create(
        empleado=con_historial, primer_dia=date(2026, 1, 3), ultimo_dia=date(2026, 1, 4), autor=jefe
    )
    assert "tiene vacaciones" in _errores(_enviar(cliente, con_historial, ADELANTE))
    _sin_cambios(con_historial)


def test_hacia_adelante_con_falta_marcada(
    cliente: Client, con_historial: Empleado, jefe: User
) -> None:
    MovimientoEmpleado.objects.create(
        empleado=con_historial,
        tipo="FALTA_MARCADA",
        fecha=date(2026, 1, 6),
        motivo="No se presentó",
        autor=jefe,
    )
    assert "06/01/2026" in _errores(_enviar(cliente, con_historial, ADELANTE))
    _sin_cambios(con_historial)


def test_hacia_adelante_con_cambio_de_horario_antes(
    cliente: Client, con_historial: Empleado, horario: Horario
) -> None:
    AsignacionHorario.objects.create(
        empleado=con_historial, horario=horario, vigente_desde=date(2026, 1, 7)
    )
    html = _errores(_enviar(cliente, con_historial, ADELANTE))
    assert "cambio de horario desde el 07/01/2026" in html
    _sin_cambios(con_historial)


# --- Datos inválidos y anomalías ------------------------------------------------------


@pytest.mark.parametrize(
    "fecha",
    [
        "2026-01-01",  # la misma
        "2019-12-31",
        "2099-01-01",
        "31/12/2025",
        "",
        "\uff12\uff10\uff12\uff15-\uff11\uff12-\uff12\uff12",  # dígitos de ancho completo
        "2025-12-22' OR 1=1",
    ],
)
def test_fecha_invalida(cliente: Client, empleado: Empleado, fecha: str) -> None:
    _errores(_enviar(cliente, empleado, fecha))
    _sin_cambios(empleado)


@pytest.mark.parametrize("motivo", ["", "   ", "12345", "a b c", "x" * 201])
def test_motivo_invalido(cliente: Client, con_historial: Empleado, motivo: str) -> None:
    for paso in ("revisar", "guardar"):
        _errores(_enviar(cliente, con_historial, ATRAS, paso=paso, motivo=motivo))
    _sin_cambios(con_historial)
    assert AsignacionPuesto.objects.filter(empleado=con_historial).count() == 1


def test_fecha_y_motivo_mal_marca_los_dos(cliente: Client, empleado: Empleado) -> None:
    html = _errores(_enviar(cliente, empleado, ALTA, motivo="123", paso="revisar"))
    assert "esa ya es su fecha de ingreso" in html.lower()
    assert "3 letras" in html


def test_despues_de_la_baja(cliente: Client, empleado: Empleado, jefe: User) -> None:
    servicio.dar_de_baja(empleado.pk, date(2026, 1, 5), "Renuncia voluntaria", jefe)
    assert "antes de su baja" in _errores(_enviar(cliente, empleado, ADELANTE))
    _sin_cambios(empleado)


def test_antes_del_nacimiento(cliente: Client, empleado: Empleado) -> None:
    empleado.fecha_nacimiento = date(2025, 12, 25)
    empleado.save()
    assert "nacimiento" in _errores(_enviar(cliente, empleado, ATRAS))
    _sin_cambios(empleado)


def test_doble_envio_guarda_una(cliente: Client, con_historial: Empleado) -> None:
    assert _enviar(cliente, con_historial, ATRAS).status_code == 302
    r = _enviar(cliente, con_historial, ATRAS)
    assert r.status_code == 302
    assert "ya estaba guardada" in cliente.get(r["Location"]).content.decode()
    assert MovimientoEmpleado.objects.filter(tipo="CAMBIO_INGRESO").count() == 1
    assert AsignacionPuesto.objects.filter(empleado=con_historial).count() == 2
    assert AsignacionHorario.objects.filter(empleado=con_historial).count() == 2


def test_otro_administrador_la_cambio_mientras_revisaba(
    cliente: Client, con_historial: Empleado
) -> None:
    # Confirmó viendo el 01/01, pero en medio ya la movieron al 22/12.
    assert _enviar(cliente, con_historial, ATRAS).status_code == 302
    html = _errores(_enviar(cliente, con_historial, date(2025, 12, 20), version="2026-01-01"))
    assert "cambió mientras revisabas" in html
    con_historial.refresh_from_db()
    assert con_historial.fecha_alta == ATRAS


def test_version_alterada_no_guarda(cliente: Client, con_historial: Empleado) -> None:
    _errores(_enviar(cliente, con_historial, ATRAS, version="no-es-fecha"))
    _sin_cambios(con_historial)


def test_cambiar_algo_regresa_con_lo_escrito(cliente: Client, con_historial: Empleado) -> None:
    html = _enviar(cliente, con_historial, ATRAS, paso="editar").content.decode()
    assert 'value="2025-12-22"' in html and "Se capturó mal" in html
    assert 'role="alert"' not in html
    _sin_cambios(con_historial)


def test_paso_desconocido_no_guarda(cliente: Client, con_historial: Empleado) -> None:
    assert _enviar(cliente, con_historial, ATRAS, paso="borrar").status_code == 200
    _sin_cambios(con_historial)


# --- Dónde se ve --------------------------------------------------------------------


def test_sale_en_cambios_recientes_historial_y_bitacora(
    cliente: Client, con_historial: Empleado
) -> None:
    _enviar(cliente, con_historial, ATRAS)
    inicio = cliente.get("/panel/").content.decode()
    assert "Corrección de fecha de ingreso" in inicio and "ingresó el 22/12/2025" in inicio
    ficha = cliente.get(f"/panel/empleados/{con_historial.pk}/").content.decode()
    assert "Corrección de fecha de ingreso" in ficha
    bitacora = cliente.get("/panel/bitacora/").content.decode()
    assert "Corrigió la fecha de ingreso de" in bitacora
