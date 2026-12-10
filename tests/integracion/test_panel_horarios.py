"""Panel, Horarios (D-124): catálogo de horarios y horario de cada persona con fecha desde."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.evaluacion import Incidencia
from asistencia.personal import empleados
from asistencia.personal import horarios as servicio
from asistencia.personal.models import (
    AsignacionHorario,
    Empleado,
    Horario,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.registros.calculo import SIN_HORARIO, evaluar_periodo
from asistencia.registros.models import Checada
from tests.integracion.utiles import a_mediodia, cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


@pytest.fixture(autouse=True)
def _a_mediodia() -> Iterator[None]:
    """Fuera de la medianoche: el "hoy" del centro y el del puesto coinciden."""
    with a_mediodia():
        yield


CANCUN = ZoneInfo("America/Cancun")
MOTIVO = "Cambio de turno pedido por el cliente"
LISTA = "/panel/horarios/"
NUEVO = "/panel/horarios/nuevo/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_horarios", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _datos(nombre: str = "Matutino", entrada: str = "07:00", salida: str = "15:00") -> Any:
    return servicio.DatosHorario(
        nombre=nombre, entrada=time.fromisoformat(entrada), salida=time.fromisoformat(salida)
    )


@pytest.fixture
def siete(jefe: User) -> Horario:
    return servicio.crear(_datos("Siete a tres", "07:00", "15:00"), jefe)


@pytest.fixture
def ocho(jefe: User) -> Horario:
    return servicio.crear(_datos("Ocho a cuatro", "08:00", "16:00"), jefe)


@pytest.fixture
def hoy() -> date:
    return empleados.hoy()


@pytest.fixture
def ana(puesto: Puesto, empresa: Empresa, siete: Horario, jefe: User, hoy: date) -> Empleado:
    """Entra a las 7 desde hace 30 días."""
    e = Empleado.objects.create(
        nombre_completo="Ana Horario Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=hoy - timedelta(days=30),
    )
    AsignacionHorario.objects.create(
        empleado=e, horario=siete, vigente_desde=e.fecha_alta, autor=jefe
    )
    return e


def _asignar(e: Empleado, h: Horario, desde: date, autor: User, motivo: str = MOTIVO) -> Any:
    return servicio.asignar(e.pk, h.pk, desde, motivo, autor, "10.0.0.2")


def _checar_8(e: Empleado, d: Dispositivo, dia: date) -> None:
    Checada.objects.create(
        empleado=e,
        dispositivo=d,
        puesto=e.puesto,
        fuera_de_puesto=False,
        zona_horaria="America/Cancun",
        tipo="ENTRADA",
        registrada_en=datetime.combine(dia, time(8, 0), tzinfo=CANCUN),
        fecha_local=dia,
        id_solicitud=uuid.uuid4(),
    )


def _entre_semana(dia: date) -> date:
    """El día hábil (lunes a viernes) más cercano hacia atrás."""
    while dia.weekday() >= 5:
        dia -= timedelta(days=1)
    return dia


def _incidencias(e: Empleado, dia: date) -> frozenset[Incidencia]:
    r = evaluar_periodo([Empleado.objects.select_related("puesto").get(pk=e.pk)], dia, dia)[e.pk]
    res = r[0].resultado
    return frozenset() if res is None else res.incidencias


def _errores(ex: Any) -> dict[str, str]:
    errores: dict[str, str] = ex.value.errores
    return errores


# --- Catálogo: crear ---------------------------------------------------------------------


def test_crear_horario(jefe: User) -> None:
    h = servicio.crear(_datos("  Matutino   de   prueba ", "07:00", "15:30"), jefe, "10.0.0.2")
    assert (h.nombre, h.hora_entrada, h.duracion_min, h.activo) == (
        "Matutino de prueba",
        time(7),
        510,
        True,
    )
    b = Bitacora.objects.get(accion="HORARIO_CREADO")
    assert b.detalle == {"nombre": "Matutino de prueba", "entrada": "07:00", "duracion_min": 510}


def test_crear_quita_los_segundos(jefe: User) -> None:
    h = servicio.crear(servicio.DatosHorario("Con segundos", time(7, 0, 59), time(15, 0, 30)), jefe)
    assert h.hora_entrada == time(7) and h.duracion_min == 480


def test_doble_envio_crea_uno(jefe: User) -> None:
    servicio.crear(_datos(), jefe)
    with pytest.raises(servicio.HorarioYaGuardado):
        servicio.crear(_datos(), jefe)
    assert Horario.objects.count() == 1


@pytest.mark.parametrize("nombre", ["matutino", "MATUTINO", "Matutíno", " matutino "])
def test_nombre_repetido(jefe: User, nombre: str) -> None:
    servicio.crear(_datos("Matutino"), jefe)
    with pytest.raises(empleados.DatosInvalidos, match="Ya hay un horario"):
        servicio.crear(_datos(nombre, "08:00", "16:00"), jefe)


def test_nombre_repetido_de_uno_inactivo_lo_dice(jefe: User) -> None:
    h = servicio.crear(_datos("Matutino"), jefe)
    servicio.cambiar_estado(h.pk, False, jefe)
    with pytest.raises(empleados.DatosInvalidos, match="está inactivo"):
        servicio.crear(_datos("Matutino", "08:00", "16:00"), jefe)


@pytest.mark.parametrize(
    ("entrada", "salida", "mensaje"),
    [
        ("15:00", "07:00", "después de la entrada"),
        ("07:00", "07:00", "después de la entrada"),
        ("22:00", "06:00", "solo hay turnos de día"),
        ("07:00", "07:59", "al menos una hora"),
        ("00:00", "23:59", ""),
    ],
)
def test_horas(jefe: User, entrada: str, salida: str, mensaje: str) -> None:
    if not mensaje:
        assert servicio.crear(_datos("Largo", entrada, salida), jefe).duracion_min == 1439
        return
    with pytest.raises(empleados.DatosInvalidos, match=mensaje) as ex:
        servicio.crear(_datos("Malo", entrada, salida), jefe)
    assert ex.value.campo == "salida"
    assert not Horario.objects.exists()


@pytest.mark.parametrize("nombre", ["", "   ", "123", "7-15", "​​", "x" * 101])
def test_nombre_invalido(jefe: User, nombre: str) -> None:
    with pytest.raises(empleados.DatosInvalidos) as ex:
        servicio.crear(_datos(nombre), jefe)
    assert ex.value.campo == "nombre"


def test_todos_los_errores_a_la_vez(jefe: User) -> None:
    with pytest.raises(empleados.DatosInvalidos) as ex:
        servicio.crear(_datos("", "15:00", "07:00"), jefe)
    assert set(_errores(ex)) == {"nombre", "salida"}


# --- Catálogo: cambiar y desactivar ----------------------------------------------------------


def test_sin_asignar_se_cambian_las_horas(jefe: User, ocho: Horario) -> None:
    assert servicio.cambiar(ocho.pk, _datos("Ocho y media", "08:30", "16:30"), jefe) == [
        "hora_entrada",
        "duracion_min",
        "nombre",
    ]
    ocho.refresh_from_db()
    assert ocho.hora_entrada == time(8, 30)
    assert Bitacora.objects.filter(accion="HORARIO_CAMBIADO").count() == 1


def test_asignado_solo_se_renombra(jefe: User, siete: Horario, ana: Empleado) -> None:
    with pytest.raises(empleados.DatosInvalidos, match="sus horas no se cambian"):
        servicio.cambiar(siete.pk, _datos("Siete a tres", "08:00", "16:00"), jefe)
    assert servicio.cambiar(siete.pk, _datos("Matutino", "07:00", "15:00"), jefe) == ["nombre"]
    siete.refresh_from_db()
    assert (siete.nombre, siete.hora_entrada) == ("Matutino", time(7))


def test_cambiar_sin_cambios(jefe: User, siete: Horario) -> None:
    assert servicio.cambiar(siete.pk, _datos("Siete a tres", "07:00", "15:00"), jefe) == []
    assert not Bitacora.objects.filter(accion="HORARIO_CAMBIADO").exists()


def test_renombrar_a_uno_que_existe(jefe: User, siete: Horario, ocho: Horario) -> None:
    with pytest.raises(empleados.DatosInvalidos, match="Ya hay un horario"):
        servicio.cambiar(ocho.pk, _datos("SIETE A TRES", "08:00", "16:00"), jefe)


def test_desactivar_y_reactivar(jefe: User, siete: Horario, ana: Empleado, hoy: date) -> None:
    assert servicio.cambiar_estado(siete.pk, False, jefe)
    assert not servicio.cambiar_estado(siete.pk, False, jefe)  # doble envío
    # Quien lo tiene lo conserva.
    assert servicio.personas_por_horario(hoy) == {siete.pk: 1}
    with pytest.raises(empleados.DatosInvalidos, match="horario activo"):
        _asignar(ana, siete, hoy, jefe)
    assert servicio.cambiar_estado(siete.pk, True, jefe)
    assert (
        list(
            Bitacora.objects.filter(accion__startswith="HORARIO_").values_list("accion", flat=True)
        ).count("HORARIO_DESACTIVADO")
        == 1
    )


def test_alta_rechaza_un_horario_inactivo(
    jefe: User, siete: Horario, puesto: Puesto, empresa: Empresa, hoy: date
) -> None:
    servicio.cambiar_estado(siete.pk, False, jefe)
    datos = empleados.DatosAlta(
        persona=empleados.DatosPersona("Beto Alta Ficticio", "GUARDIA", "", None, ""),
        empresa_id=empresa.pk,
        puesto_id=puesto.pk,
        horario_id=siete.pk,
        fecha_alta=hoy,
    )
    with pytest.raises(empleados.DatosInvalidos) as ex:
        empleados.dar_de_alta(datos, jefe)
    assert "horario" in _errores(ex)


# --- Horario de una persona --------------------------------------------------------------------


def test_cambio_con_fecha_pasada_corrige_desde_ahi(
    ana: Empleado, ocho: Horario, jefe: User, dispositivo: Dispositivo, hoy: date
) -> None:
    antes, despues = _entre_semana(hoy - timedelta(days=8)), _entre_semana(hoy - timedelta(days=1))
    for dia in (antes, despues):
        _checar_8(ana, dispositivo, dia)
    # Con el horario de las 7, llegar a las 8 es retardo los dos días.
    assert all(Incidencia.RETARDO in _incidencias(ana, d) for d in (antes, despues))
    _asignar(ana, ocho, despues - timedelta(days=2), jefe)
    assert Incidencia.RETARDO in _incidencias(ana, antes)  # antes de la fecha no cambia
    assert Incidencia.RETARDO not in _incidencias(ana, despues)


def test_cambio_programado(
    ana: Empleado, ocho: Horario, siete: Horario, jefe: User, hoy: date
) -> None:
    _asignar(ana, ocho, hoy + timedelta(days=10), jefe)
    assert servicio.horario_en(ana, hoy).horario == siete  # type: ignore[union-attr]
    assert servicio.horario_en(ana, hoy + timedelta(days=10)).horario == ocho  # type: ignore[union-attr]
    m = MovimientoEmpleado.objects.get(tipo=TipoMovimiento.CAMBIO_HORARIO)
    assert m.fecha == hoy + timedelta(days=10) and m.motivo == MOTIVO
    b = Bitacora.objects.get(accion="EMPLEADO_HORARIO")
    assert b.detalle == {
        "antes": siete.pk,
        "despues": ocho.pk,
        "desde": (hoy + timedelta(days=10)).isoformat(),
    }
    assert MOTIVO not in str(b.detalle)


@pytest.mark.parametrize(
    ("dias", "mensaje"),
    [(61, "60 días adelante"), (-31, "desde su ingreso")],
)
def test_fecha_fuera_de_rango(
    ana: Empleado, ocho: Horario, jefe: User, hoy: date, dias: int, mensaje: str
) -> None:
    with pytest.raises(empleados.DatosInvalidos, match=mensaje):
        _asignar(ana, ocho, hoy + timedelta(days=dias), jefe)
    assert not MovimientoEmpleado.objects.filter(tipo=TipoMovimiento.CAMBIO_HORARIO).exists()


def test_cerca_de_medianoche_vale_el_dia_del_puesto(
    ana: Empleado, ocho: Horario, jefe: User
) -> None:
    """11:50 p.m. en el centro: en Cancún (el puesto) ya es mañana, y los 60 días
    se cuentan desde el día del puesto, el mismo que muestra la pantalla."""
    import time_machine

    centro = datetime.now(ZoneInfo("America/Mexico_City")).replace(
        hour=23, minute=50, second=0, microsecond=0
    )
    with time_machine.travel(centro, tick=False):
        dia_puesto = timezone.now().astimezone(ZoneInfo("America/Cancun")).date()
        assert dia_puesto == centro.date() + timedelta(days=1)
        with pytest.raises(empleados.DatosInvalidos, match="60 días adelante"):
            _asignar(ana, ocho, dia_puesto + timedelta(days=61), jefe)
        _asignar(ana, ocho, dia_puesto + timedelta(days=60), jefe)


def test_limites_exactos(
    ana: Empleado, ocho: Horario, siete: Horario, jefe: User, hoy: date
) -> None:
    _asignar(ana, ocho, hoy + timedelta(days=60), jefe)
    _asignar(ana, ocho, ana.fecha_alta, jefe)


def test_no_despues_de_la_baja(ana: Empleado, ocho: Horario, jefe: User, hoy: date) -> None:
    Empleado.objects.filter(pk=ana.pk).update(fecha_baja=hoy)
    with pytest.raises(empleados.DatosInvalidos, match="Tiene baja"):
        _asignar(ana, ocho, hoy + timedelta(days=1), jefe)


def test_mismo_horario_y_doble_envio(
    ana: Empleado, siete: Horario, ocho: Horario, jefe: User, hoy: date
) -> None:
    with pytest.raises(empleados.DatosInvalidos, match="ya tenía ese horario"):
        _asignar(ana, siete, hoy, jefe)
    _asignar(ana, ocho, hoy, jefe)
    with pytest.raises(empleados.YaGuardado):
        _asignar(ana, ocho, hoy, jefe)
    assert MovimientoEmpleado.objects.filter(tipo=TipoMovimiento.CAMBIO_HORARIO).count() == 1


def test_misma_fecha_vale_la_ultima(
    ana: Empleado, siete: Horario, ocho: Horario, jefe: User, hoy: date
) -> None:
    """Un error se corrige con otra asignación de la misma fecha."""
    _asignar(ana, ocho, hoy, jefe)
    _asignar(ana, siete, hoy, jefe, motivo="Me equivoqué de horario")
    assert servicio.horario_en(ana, hoy).horario == siete  # type: ignore[union-attr]
    from asistencia.panel import consultas as q

    assert q.horarios_en({ana.pk: hoy})[ana.pk] == siete.a_dominio()
    assert q.horarios_por_fecha(ana.pk, [hoy])[hoy] == siete.a_dominio()


@pytest.mark.parametrize("motivo", ["", "123", "  ", "x" * 201])
def test_motivo_invalido(ana: Empleado, ocho: Horario, jefe: User, hoy: date, motivo: str) -> None:
    with pytest.raises(empleados.DatosInvalidos) as ex:
        _asignar(ana, ocho, hoy, jefe, motivo=motivo)
    assert "motivo" in _errores(ex)


def test_errores_a_la_vez(ana: Empleado, ocho: Horario, jefe: User, hoy: date) -> None:
    servicio.cambiar_estado(ocho.pk, False, jefe)
    with pytest.raises(empleados.DatosInvalidos) as ex:
        _asignar(ana, ocho, hoy + timedelta(days=90), jefe, motivo="1")
    assert set(_errores(ex)) == {"motivo", "horario", "desde"}


def test_historial_de_solo_insercion(ana: Empleado) -> None:
    a = AsignacionHorario.objects.get(empleado=ana)
    with pytest.raises(RegistroInmutable):
        a.save()
    with pytest.raises(RegistroInmutable):
        AsignacionHorario.objects.filter(pk=a.pk).update(vigente_desde=date(2026, 1, 1))
    with pytest.raises(RegistroInmutable):
        a.delete()
    for sql in (
        "UPDATE personal_asignacionhorario SET vigente_desde = '2026-01-01'",
        "DELETE FROM personal_asignacionhorario",
    ):
        with (
            pytest.raises(Exception, match="solo inserción"),
            transaction.atomic(),
            connection.cursor() as c,
        ):
            c.execute(sql)
    assert AsignacionHorario.objects.filter(empleado=ana).count() == 1


# --- Pantallas -------------------------------------------------------------------------------


def test_exige_administrador(ana: Empleado, siete: Horario) -> None:
    anonimo = Client()
    rutas = [
        LISTA,
        NUEVO,
        f"{LISTA}{siete.pk}/",
        f"{LISTA}{siete.pk}/estado/",
        f"/panel/empleados/{ana.pk}/horario/",
    ]
    for ruta in rutas:
        assert anonimo.get(ruta).status_code == 404
        assert anonimo.post(ruta, {"nombre": "X", "activo": "0"}).status_code == 404
    assert Horario.objects.filter(activo=True).count() == 1


def test_menu_y_lista(cliente: Client, ana: Empleado, siete: Horario, ocho: Horario) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/horarios/"' in html
    assert "Siete a tres" in html and "7:00 a.m. a 3:00 p.m." in html and "8 h" in html
    assert "Personal por hora de entrada" in html
    assert "Renombrar" in html and "Cambiar" in html  # siete ya se usó; ocho no


def test_aviso_de_personas_sin_horario(
    cliente: Client, ana: Empleado, puesto: Puesto, empresa: Empresa, hoy: date
) -> None:
    Empleado.objects.create(
        nombre_completo="Ceci Sin Horario Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=hoy - timedelta(days=2),
    )
    html = cliente.get(LISTA).content.decode()
    assert "1 persona activa no tiene horario hoy" in html
    assert "/panel/asistencia/?estado=ERROR" in html


def test_inactivos_ocultos_por_omision(cliente: Client, jefe: User, ocho: Horario) -> None:
    servicio.cambiar_estado(ocho.pk, False, jefe)
    assert "Ocho a cuatro" not in cliente.get(LISTA).content.decode()
    html = cliente.get(f"{LISTA}?inactivos=1").content.decode()
    assert "Ocho a cuatro" in html and "Inactivo" in html and "Reactivar" in html


def test_crear_desde_la_pantalla(cliente: Client) -> None:
    datos = {"nombre": "Vespertino", "entrada": "14:00", "salida": "22:00"}
    r = cliente.post(NUEVO, datos)
    assert r.status_code == 302 and r["Location"] == LISTA
    assert cliente.post(NUEVO, datos).status_code == 302  # doble envío
    assert Horario.objects.filter(nombre="Vespertino").count() == 1
    assert "ya estaba guardado" in cliente.get(LISTA).content.decode()


@pytest.mark.parametrize(
    "datos",
    [
        {"nombre": "Malo", "entrada": "25:00", "salida": "15:00"},
        {"nombre": "Malo", "entrada": "7", "salida": "15:00"},
        {"nombre": "Malo", "entrada": "\uff17:00", "salida": "15:00"},  # dígito de ancho completo
        {"nombre": "Malo", "entrada": "07:00", "salida": ""},
        {"nombre": "Malo", "entrada": "15:00", "salida": "07:00"},
        {"nombre": "123", "entrada": "07:00", "salida": "15:00"},
        {"nombre": "", "entrada": "", "salida": ""},
    ],
)
def test_datos_raros_al_crear(cliente: Client, datos: dict[str, str]) -> None:
    r = cliente.post(NUEVO, datos)
    assert r.status_code == 200 and 'role="alert"' in r.content.decode()
    assert not Horario.objects.exists()


def test_renombrar_uno_usado_ignora_horas_falsificadas(
    cliente: Client, siete: Horario, ana: Empleado
) -> None:
    html = cliente.get(f"{LISTA}{siete.pk}/").content.decode()
    assert 'name="entrada"' not in html and "las horas no se cambian" in html
    r = cliente.post(
        f"{LISTA}{siete.pk}/", {"nombre": "Matutino", "entrada": "09:00", "salida": "17:00"}
    )
    assert r.status_code == 302
    siete.refresh_from_db()
    assert (siete.nombre, siete.hora_entrada, siete.duracion_min) == ("Matutino", time(7), 480)


def test_desactivar_desde_la_pantalla(cliente: Client, siete: Horario, ana: Empleado) -> None:
    html = cliente.get(f"{LISTA}{siete.pk}/estado/").content.decode()
    assert "1 persona" in html and "conserva" in html
    assert cliente.post(f"{LISTA}{siete.pk}/estado/", {"activo": "2"}).status_code == 404
    r = cliente.post(f"{LISTA}{siete.pk}/estado/", {"activo": "0"})
    assert r.status_code == 302
    siete.refresh_from_db()
    assert not siete.activo
    assert "Horario desactivado: Siete a tres" in cliente.get(LISTA).content.decode()
    assert "Siete a tres" not in cliente.get("/panel/empleados/alta/").content.decode()


@pytest.mark.parametrize("ruta", ["/panel/horarios/999999/", "/panel/horarios/999999/estado/"])
def test_horario_inexistente(cliente: Client, ruta: str) -> None:
    assert cliente.get(ruta).status_code == 404


def test_asignar_desde_la_pantalla(
    cliente: Client, ana: Empleado, ocho: Horario, hoy: date
) -> None:
    url = f"/panel/empleados/{ana.pk}/horario/"
    html = cliente.get(url).content.decode()
    assert "Horario actual: Siete a tres: 7:00 a.m. a 3:00 p.m. Desde" in html
    assert "Historial de horario" in html
    desde = hoy + timedelta(days=7)
    r = cliente.post(url, {"horario": str(ocho.pk), "desde": desde.isoformat(), "motivo": MOTIVO})
    assert r.status_code == 302
    assert r["Location"] == f"/panel/empleados/{ana.pk}/?mes={desde:%Y-%m}"
    ficha = cliente.get(r["Location"]).content.decode()
    assert f"Horario guardado desde el {desde:%d/%m/%Y}." in ficha and ".." not in ficha
    assert "Cambio de horario" in ficha and "Cambiar horario" in ficha
    assert "Cambio de horario" in cliente.get("/panel/").content.decode()


@pytest.mark.parametrize(
    "datos",
    [
        {"horario": "abc", "desde": "2026-12-01", "motivo": MOTIVO},
        {"horario": "999999", "desde": "2026-12-01", "motivo": MOTIVO},
        {"horario": "", "desde": "2026-02-30", "motivo": MOTIVO},
        {"horario": "", "desde": "", "motivo": "12345"},
    ],
)
def test_datos_raros_al_asignar(cliente: Client, ana: Empleado, datos: dict[str, str]) -> None:
    r = cliente.post(f"/panel/empleados/{ana.pk}/horario/", datos)
    assert r.status_code == 200 and 'role="alert"' in r.content.decode()
    assert AsignacionHorario.objects.filter(empleado=ana).count() == 1


def test_asignar_horario_desde_asistencia(
    cliente: Client, puesto: Puesto, empresa: Empresa, hoy: date, siete: Horario
) -> None:
    e = Empleado.objects.create(
        nombre_completo="Dora Sin Horario Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=hoy - timedelta(days=2),
    )
    r = evaluar_periodo([Empleado.objects.select_related("puesto").get(pk=e.pk)], hoy, hoy)
    assert r[e.pk][0].error == SIN_HORARIO
    html = cliente.get("/panel/asistencia/?estado=ERROR").content.decode()
    assert f'href="/panel/empleados/{e.pk}/horario/?desde={hoy.isoformat()}"' in html
    ficha = cliente.get(f"/panel/empleados/{e.pk}/").content.decode()
    assert "Asignar horario" in ficha
    pagina = cliente.get(f"/panel/empleados/{e.pk}/horario/").content.decode()
    assert "Hoy no tiene horario" in pagina and "Nunca ha tenido horario" in pagina


def test_sin_horarios_activos_lo_dice(
    cliente: Client, ana: Empleado, siete: Horario, jefe: User
) -> None:
    servicio.cambiar_estado(siete.pk, False, jefe)
    html = cliente.get(f"/panel/empleados/{ana.pk}/horario/").content.decode()
    assert "No hay horarios activos" in html and 'name="motivo"' not in html


def test_aviso_de_cambio_programado_despues(
    cliente: Client, ana: Empleado, ocho: Horario, siete: Horario, jefe: User, hoy: date
) -> None:
    """Corregir el pasado cuando ya hay un cambio programado: se avisa hasta cuándo vale."""
    _asignar(ana, ocho, hoy + timedelta(days=10), jefe)
    desde = hoy - timedelta(days=5)
    r = cliente.post(
        f"/panel/empleados/{ana.pk}/horario/",
        {"horario": str(ocho.pk), "desde": desde.isoformat(), "motivo": MOTIVO},
        follow=True,
    )
    html = r.content.decode()
    assert f"Vale hasta el día anterior al {hoy + timedelta(days=10):%d/%m/%Y}" in html
    assert "cuando cambia a Ocho a cuatro: 8:00 a.m. a 4:00 p.m.<" in html


# --- Revisión independiente (D-126) --------------------------------------------------


def test_aviso_nombra_la_correccion_que_vale(
    cliente: Client, ana: Empleado, ocho: Horario, siete: Horario, jefe: User, hoy: date
) -> None:
    nueve = servicio.crear(_datos("Nueve a cinco", "09:00", "17:00"), jefe)
    despues = hoy + timedelta(days=10)
    _asignar(ana, ocho, despues, jefe)
    _asignar(ana, nueve, despues, jefe, motivo="Era el de las nueve")
    r = cliente.post(
        f"/panel/empleados/{ana.pk}/horario/",
        {"horario": str(ocho.pk), "desde": (hoy - timedelta(days=5)).isoformat(), "motivo": MOTIVO},
        follow=True,
    )
    assert "cuando cambia a Nueve a cinco" in r.content.decode()


def test_vale_la_de_mayor_id_aunque_el_reloj_se_atrase(
    ana: Empleado, ocho: Horario, siete: Horario, jefe: User, hoy: date
) -> None:
    """La creada después gana aunque su hora de creación sea anterior (reloj atrasado)."""
    AsignacionHorario.objects.create(
        empleado=ana,
        horario=ocho,
        vigente_desde=hoy - timedelta(days=2),
        creada_en=datetime(2030, 1, 1, tzinfo=CANCUN),
    )
    AsignacionHorario.objects.create(
        empleado=ana,
        horario=siete,
        vigente_desde=hoy - timedelta(days=2),
        creada_en=datetime(2020, 1, 1, tzinfo=CANCUN),
    )
    from asistencia.panel import consultas as q

    e = Empleado.objects.select_related("puesto").get(pk=ana.pk)
    assert servicio.horario_en(ana, hoy).horario == siete  # type: ignore[union-attr]
    assert q.horarios_en({ana.pk: hoy})[ana.pk] == siete.a_dominio()
    dia = evaluar_periodo([e], hoy, hoy)[ana.pk][0]
    assert dia.error is None and dia.resultado is not None


def test_asignar_toma_el_dia_del_boton(cliente: Client, ana: Empleado, hoy: date) -> None:
    url = f"/panel/empleados/{ana.pk}/horario/"
    dia = hoy - timedelta(days=4)
    assert (
        f'value="{dia.isoformat()}"'
        in cliente.get(f"{url}?desde={dia.isoformat()}").content.decode()
    )
    for raro in [
        "2026-02-30",
        "\uff12\uff10\uff12\uff16-01-01",
        "abc",
        (hoy + timedelta(days=3)).isoformat(),
        "2000-01-01",
    ]:
        html = cliente.get(url, {"desde": raro}).content.decode()
        assert f'value="{hoy.isoformat()}"' in html, raro


def test_asignar_desde_el_dia_sin_horario_lo_calcula(
    cliente: Client, puesto: Puesto, empresa: Empresa, hoy: date, siete: Horario
) -> None:
    e = Empleado.objects.create(
        nombre_completo="Eva Sin Horario Ficticia",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=hoy - timedelta(days=2),
    )
    dia = hoy - timedelta(days=2)
    html = cliente.get(
        "/panel/asistencia/", {"fecha": dia.isoformat(), "estado": "ERROR"}
    ).content.decode()
    assert f"/panel/empleados/{e.pk}/horario/?desde={dia.isoformat()}" in html
    cliente.post(
        f"/panel/empleados/{e.pk}/horario/",
        {"horario": str(siete.pk), "desde": dia.isoformat(), "motivo": MOTIVO},
    )
    r = evaluar_periodo([Empleado.objects.select_related("puesto").get(pk=e.pk)], dia, dia)
    assert r[e.pk][0].error is None


def test_renombrar_uno_usado_que_termina_a_medianoche(
    cliente: Client, ana: Empleado, jefe: User, hoy: date
) -> None:
    tarde = Horario.objects.create(
        nombre="Hasta medianoche", hora_entrada=time(16), duracion_min=480
    )
    _asignar(ana, tarde, hoy, jefe)
    r = cliente.post(f"{LISTA}{tarde.pk}/", {"nombre": "Tarde larga"})
    assert r.status_code == 302
    tarde.refresh_from_db()
    assert (tarde.nombre, tarde.duracion_min) == ("Tarde larga", 480)


def test_horario_no_valido_no_tumba_la_lista(cliente: Client) -> None:
    Horario.objects.create(nombre="Cruza la noche", hora_entrada=time(22), duracion_min=480)
    html = cliente.get(LISTA).content.decode()
    assert "Cruza la noche" in html and "no válido" in html
