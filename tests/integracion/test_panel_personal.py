"""Panel, parte 7b1: alta y datos del personal, e historial de puesto (D-106, D-111)."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal import empleados as servicio
from asistencia.personal.models import (
    AsignacionHorario,
    AsignacionPuesto,
    Empleado,
    Horario,
    MovimientoEmpleado,
)
from asistencia.registros import calculo
from asistencia.registros.servicios import NombreNoEncontrado, identificar
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

ALTA = "/panel/empleados/alta/"


def _datos_url(pk: int) -> str:
    return f"/panel/empleados/{pk}/datos/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_personal", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _alta(
    cliente: Client,
    la_empresa: Empresa,
    el_puesto: Puesto,
    el_horario: Horario | None,
    /,
    **cambios: str,
) -> Any:
    datos = {
        "nombre_completo": "Rosa Elena Martínez Luna",
        "tipo": "GUARDIA",
        "empresa": str(la_empresa.pk),
        "puesto": str(el_puesto.pk),
        "horario": str(el_horario.pk) if el_horario else "",
        "fecha_alta": f"{servicio.hoy():%Y-%m-%d}",
        "telefono": "5512345678",
        "fecha_nacimiento": "1960-04-02",
        "genero": "MUJER",
    }
    datos.update(cambios)
    return cliente.post(ALTA, datos)


def _errores(r: Any) -> str:
    assert r.status_code == 200
    html: str = r.content.decode()
    assert 'aria-invalid="true"' in html and 'role="alert"' in html
    return html


# --- Acceso -------------------------------------------------------------------


def test_solo_administradores(empleado: Empleado, empresa: Empresa, puesto: Puesto) -> None:
    anonimo = Client()
    for ruta in (ALTA, _datos_url(empleado.pk)):
        assert anonimo.get(ruta).status_code == 404
        assert anonimo.post(ruta, {"nombre_completo": "Otro Nombre"}).status_code == 404
    assert Empleado.objects.count() == 1


def test_sin_csrf_se_rechaza(jefe: User, empresa: Empresa, puesto: Puesto) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _alta(c, empresa, puesto, None).status_code == 403
    assert not Empleado.objects.exists()


# --- Alta -----------------------------------------------------------------------


def test_alta_completa(
    cliente: Client, jefe: User, empresa: Empresa, puesto: Puesto, horario: Horario
) -> None:
    r = _alta(cliente, empresa, puesto, horario, nombre_completo="  Rosa Elena  Martínez Luna ")
    e = Empleado.objects.get()
    assert r.status_code == 302 and r["Location"] == f"/panel/empleados/{e.pk}/"
    assert e.nombre_completo == "Rosa Elena Martínez Luna"
    assert (e.empresa, e.puesto, e.telefono, e.genero) == (empresa, puesto, "5512345678", "MUJER")
    assert AsignacionPuesto.objects.get(empleado=e).puesto == puesto
    assert AsignacionHorario.objects.get(empleado=e).horario == horario
    m = MovimientoEmpleado.objects.get(empleado=e)
    assert (m.tipo, m.fecha, m.autor) == ("ALTA", e.fecha_alta, jefe)
    b = Bitacora.objects.get(accion="EMPLEADO_ALTA")
    # Sin el nombre ni el teléfono: solo números de catálogo.
    assert "Rosa" not in str(b.detalle) and "5512345678" not in str(b.detalle)
    assert "Alta guardada: Rosa Elena Martínez Luna" in cliente.get(r["Location"]).content.decode()


def test_recien_dada_de_alta_ya_puede_checar(
    cliente: Client, empresa: Empresa, puesto: Puesto, horario: Horario, dispositivo: Dispositivo
) -> None:
    _alta(cliente, empresa, puesto, horario)
    persona = identificar(dispositivo, "rosa elena martinez luna")
    assert persona.nombre == "Rosa Elena Martínez Luna" and persona.siguiente is not None
    # Con el nombre incompleto no la encuentra: tiene que escribirlo completo (D-111).
    with pytest.raises(NombreNoEncontrado):
        identificar(dispositivo, "Rosa Martínez")


def test_alta_sin_horario(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    html = cliente.get(ALTA).content.decode()
    assert "Sin horario por ahora" in html
    assert _alta(cliente, empresa, puesto, None).status_code == 302
    assert not AsignacionHorario.objects.exists()


@pytest.mark.parametrize(
    ("nombre", "error"),
    [
        ("", "escribe el nombre completo."),
        ("   ", "escribe el nombre completo."),
        ("Rosa", "Escribe el nombre completo con apellidos"),
        ("Rosa 123", "Escribe el nombre completo con apellidos"),
        ("123 456", "Escribe el nombre completo con apellidos"),
        ("①② ③④", "Escribe el nombre completo con apellidos"),
        # Números en lugar de letras: no la encontraría al escribir su nombre real.
        ("José L0pez", "Escribe el nombre completo con apellidos"),
        ("Rosa Lun4", "Escribe el nombre completo con apellidos"),
        ("J0se Luna", "Escribe el nombre completo con apellidos"),
        ("​​", "escribe el nombre completo."),
    ],
)
def test_nombre_invalido(
    cliente: Client, empresa: Empresa, puesto: Puesto, nombre: str, error: str
) -> None:
    html = _errores(_alta(cliente, empresa, puesto, None, nombre_completo=nombre))
    assert error.lower() in html.lower() and 'id="id_nombre_completo-e"' in html
    assert not Empleado.objects.exists()


def test_invisibles_se_quitan(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    r = _alta(cliente, empresa, puesto, None, nombre_completo="Rosa Martínez\u202e Luna\u200b")
    assert r.status_code == 302
    assert Empleado.objects.get().nombre_completo == "Rosa Martínez Luna"


def test_caracter_nulo_se_rechaza_sin_error_500(
    cliente: Client, empresa: Empresa, puesto: Puesto
) -> None:
    html = _errores(_alta(cliente, empresa, puesto, None, nombre_completo="Rosa\x00 Luna"))
    assert 'id="id_nombre_completo-e"' in html
    assert not Empleado.objects.exists()


@pytest.mark.parametrize(
    "repetido", ["Juan Pérez García", "JUAN PEREZ GARCIA", "juan  pérez garcía"]
)
def test_nombre_completo_no_se_repite(
    cliente: Client, empresa: Empresa, puesto: Puesto, empleado: Empleado, repetido: str
) -> None:
    empleado.nombre_completo = "Juan Pérez García"
    empleado.save()
    html = _errores(_alta(cliente, empresa, puesto, None, nombre_completo=repetido))
    assert "ya hay una persona activa con ese nombre completo" in html
    assert Empleado.objects.count() == 1


def test_el_nombre_de_alguien_dado_de_baja_si(
    cliente: Client, empresa: Empresa, puesto: Puesto, empleado: Empleado
) -> None:
    empleado.nombre_completo = "Juan Pérez García"
    empleado.fecha_baja = servicio.hoy() - timedelta(days=1)
    empleado.save()
    assert (
        _alta(cliente, empresa, puesto, None, nombre_completo="Juan Pérez García").status_code
        == 302
    )


def test_doble_envio_guarda_uno(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    assert _alta(cliente, empresa, puesto, None).status_code == 302
    r = _alta(cliente, empresa, puesto, None)
    e = Empleado.objects.get()
    assert r.status_code == 302 and r["Location"] == f"/panel/empleados/{e.pk}/"
    assert MovimientoEmpleado.objects.count() == 1
    assert "Esa alta ya estaba guardada." in cliente.get(r["Location"]).content.decode()


def test_otro_administrador_con_el_mismo_nombre_es_error(
    cliente: Client, empresa: Empresa, puesto: Puesto
) -> None:
    otro = User.objects.create_user(username="otro_admin", is_staff=True)
    persona = servicio.DatosPersona("Rosa Elena Martínez Luna", "GUARDIA", "", None, "MUJER")
    servicio.dar_de_alta(
        servicio.DatosAlta(persona, empresa.pk, puesto.pk, None, servicio.hoy()), otro
    )
    assert "ya hay una persona activa" in _errores(_alta(cliente, empresa, puesto, None))


@pytest.mark.parametrize(
    ("campo", "valor", "error"),
    [
        ("telefono", "12345", "10 dígitos"),
        ("telefono", "55 1234 5678", "10 dígitos"),
        ("telefono", "\uff15" * 10, "10 dígitos"),  # dígitos de ancho completo
        ("telefono", "abcdefghij", "10 dígitos"),
        ("fecha_nacimiento", "2099-01-01", "antes del ingreso"),
        ("fecha_nacimiento", "1850-01-01", "antes del ingreso"),
        ("fecha_nacimiento", "31/12/1960", "la fecha no es válida"),
        ("fecha_alta", "", "pon la fecha"),
        ("fecha_alta", "2019-12-31", "fuera del rango"),
        ("fecha_alta", "2026-02-30", "la fecha no es válida"),
        ("tipo", "JEFE", "elige el tipo"),
        ("genero", "X", "elige una opción"),
        ("empresa", "abc", "elige la empresa"),
        ("empresa", "99999999", "elige la empresa"),
        ("puesto", "99999999", "elige el puesto"),
        ("horario", "99999999", "elige un horario"),
    ],
)
def test_datos_invalidos(
    cliente: Client, empresa: Empresa, puesto: Puesto, campo: str, valor: str, error: str
) -> None:
    html = _errores(_alta(cliente, empresa, puesto, None, **{campo: valor}))
    assert error in html and f'id="id_{campo}-e"' in html
    assert not Empleado.objects.exists()


def test_ingreso_muy_adelante(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    lejos = servicio.hoy() + timedelta(days=servicio.DIAS_ADELANTE_ALTA + 1)
    html = _errores(_alta(cliente, empresa, puesto, None, fecha_alta=f"{lejos:%Y-%m-%d}"))
    assert "días adelante" in html


def test_empresa_o_puesto_inactivos(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    Empresa.objects.filter(pk=empresa.pk).update(activa=False)
    html = _errores(_alta(cliente, empresa, puesto, None))
    assert "elige la empresa" in html  # ya no está en la lista
    Empresa.objects.filter(pk=empresa.pk).update(activa=True)
    Puesto.objects.filter(pk=puesto.pk).update(activo=False)
    assert "elige el puesto" in _errores(_alta(cliente, empresa, puesto, None))
    assert not Empleado.objects.exists()


def test_texto_se_escapa(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    r = _alta(cliente, empresa, puesto, None, nombre_completo="<b>Rosa</b> Luna")
    html = cliente.get(r["Location"]).content.decode()
    assert "<b>Rosa</b>" not in html and "&lt;b&gt;Rosa&lt;/b&gt; Luna" in html


# --- Datos ------------------------------------------------------------------------


def _datos(empleado: Empleado, **cambios: str) -> dict[str, str]:
    datos = {
        "nombre_completo": empleado.nombre_completo,
        "tipo": empleado.tipo,
        "telefono": empleado.telefono,
        "fecha_nacimiento": "",
        "genero": empleado.genero,
    }
    datos.update(cambios)
    return datos


def test_cambiar_datos(cliente: Client, empleado: Empleado, jefe: User) -> None:
    r = cliente.post(_datos_url(empleado.pk), _datos(empleado, telefono="5598765432"))
    assert r.status_code == 302 and r["Location"] == f"/panel/empleados/{empleado.pk}/"
    empleado.refresh_from_db()
    assert empleado.telefono == "5598765432"
    m = MovimientoEmpleado.objects.get(tipo="DATOS")
    assert m.campos == ["telefono"] and m.autor == jefe
    b = Bitacora.objects.get(accion="EMPLEADO_DATOS")
    assert b.detalle == {"campos": ["telefono"]}
    # Otra vez lo mismo: nada cambia ni se repite el registro.
    r = cliente.post(_datos_url(empleado.pk), _datos(empleado, telefono="5598765432"))
    assert "No hubo cambios." in cliente.get(r["Location"]).content.decode()
    assert MovimientoEmpleado.objects.filter(tipo="DATOS").count() == 1


def test_cambiar_nombre_avisa(cliente: Client, empleado: Empleado, dispositivo: Any) -> None:
    r = cliente.post(_datos_url(empleado.pk), _datos(empleado, nombre_completo="Juan Pérez Ruiz"))
    assert "ahora debe checar con el nombre nuevo" in cliente.get(r["Location"]).content.decode()
    assert identificar(dispositivo, "juan perez ruiz").nombre == "Juan Pérez Ruiz"


def test_cambiar_a_un_nombre_repetido(
    cliente: Client, empleado: Empleado, empresa: Empresa, puesto: Puesto, jefe: User
) -> None:
    persona = servicio.DatosPersona("Rosa Elena Martínez Luna", "GUARDIA", "", None, "MUJER")
    servicio.dar_de_alta(
        servicio.DatosAlta(persona, empresa.pk, puesto.pk, None, servicio.hoy()), jefe
    )
    r = cliente.post(
        _datos_url(empleado.pk), _datos(empleado, nombre_completo="rosa elena martinez luna")
    )
    assert "otra persona activa con ese nombre" in _errores(r)


def test_la_empresa_no_se_cambia(cliente: Client, empleado: Empleado) -> None:
    otra = Empresa.objects.create(nombre="Otra empresa ficticia")
    datos = _datos(empleado, empresa=str(otra.pk), puesto="1", fecha_alta="2020-01-01")
    cliente.post(_datos_url(empleado.pk), datos)
    antes = (empleado.empresa_id, empleado.puesto_id, empleado.fecha_alta)
    empleado.refresh_from_db()
    assert (empleado.empresa_id, empleado.puesto_id, empleado.fecha_alta) == antes


def test_datos_de_alguien_que_no_existe(cliente: Client) -> None:
    assert cliente.get(_datos_url(99999999)).status_code == 404
    assert cliente.post(_datos_url(99999999), {"nombre_completo": "A B"}).status_code == 404


# --- Historial de puesto y cálculo ----------------------------------------------------


def test_zona_del_dia() -> None:
    respaldo = ZoneInfo("America/Mexico_City")
    historial = [
        (date(2026, 1, 1), "America/Cancun"),
        (date(2026, 3, 1), "America/Tijuana"),
        (date(2026, 3, 1), "America/Hermosillo"),  # misma fecha: vale la creada después
    ]
    zona = calculo.zona_del_dia
    assert zona(historial, date(2025, 12, 31), respaldo) == respaldo
    assert zona(historial, date(2026, 2, 28), respaldo) == ZoneInfo("America/Cancun")
    assert zona(historial, date(2026, 3, 1), respaldo) == ZoneInfo("America/Hermosillo")
    assert zona([], date(2026, 3, 1), respaldo) == respaldo


def test_cada_dia_se_calcula_en_la_zona_de_su_puesto(
    empleado: Empleado, puesto: Puesto, jefe: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    antes = Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto en Tijuana", zona_horaria="America/Tijuana"
    )
    AsignacionPuesto.objects.create(
        empleado=empleado, puesto=antes, vigente_desde=date(2026, 11, 1), autor=jefe
    )
    AsignacionPuesto.objects.create(
        empleado=empleado, puesto=puesto, vigente_desde=date(2026, 11, 20), autor=jefe
    )
    zonas: dict[date, str] = {}
    real = calculo._evaluar

    def espia(e: Any, fecha: date, zona: ZoneInfo, *args: Any) -> Any:
        zonas[fecha] = str(zona)
        return real(e, fecha, zona, *args)

    monkeypatch.setattr(calculo, "_evaluar", espia)
    e = Empleado.objects.select_related("puesto").get(pk=empleado.pk)
    calculo.evaluar_periodo([e], date(2026, 11, 18), date(2026, 11, 21))
    assert zonas[date(2026, 11, 19)] == "America/Tijuana"
    assert zonas[date(2026, 11, 20)] == puesto.zona_horaria


def test_historial_y_movimientos_inmutables(empleado: Empleado, puesto: Puesto, jefe: User) -> None:
    a = AsignacionPuesto.objects.create(
        empleado=empleado, puesto=puesto, vigente_desde=empleado.fecha_alta, autor=jefe
    )
    m = MovimientoEmpleado.objects.create(empleado=empleado, tipo="ALTA", autor=jefe)
    for obj in (a, m):
        with pytest.raises(RegistroInmutable):
            obj.save()
        with pytest.raises(RegistroInmutable):
            obj.delete()


@pytest.mark.parametrize(("tipo", "motivo"), [("BAJA", ""), ("BAJA", "  "), ("X", "Motivo")])
def test_la_base_exige_tipo_y_motivo(
    empleado: Empleado, jefe: User, tipo: str, motivo: str
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        MovimientoEmpleado.objects.create(empleado=empleado, tipo=tipo, motivo=motivo, autor=jefe)


def test_nada_personal_va_a_los_logs(
    cliente: Client, empresa: Empresa, puesto: Puesto, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    _alta(cliente, empresa, puesto, None)
    _alta(cliente, empresa, puesto, None, telefono="12")
    assert "Rosa" not in caplog.text and "5512345678" not in caplog.text


def test_todos_los_errores_de_datos_a_la_vez(
    cliente: Client, empresa: Empresa, puesto: Puesto
) -> None:
    # Así no hay que corregir un campo, enviar, y descubrir el siguiente.
    r = _alta(
        cliente,
        empresa,
        puesto,
        None,
        nombre_completo="Rosa",
        telefono="55123",
        fecha_nacimiento="2099-01-01",
    )
    html = _errores(r)
    for campo in ("nombre_completo", "telefono", "fecha_nacimiento"):
        assert f'id="id_{campo}-e"' in html, campo


@pytest.mark.parametrize("nombre", ["María O'Brien", "Consuelo Hernández-Villaseñor", "Ñoño Peña"])
def test_signos_y_enie_si(cliente: Client, empresa: Empresa, puesto: Puesto, nombre: str) -> None:
    assert _alta(cliente, empresa, puesto, None, nombre_completo=nombre).status_code == 302


@pytest.mark.parametrize(
    "cambios",
    [
        # Un error del formulario y otros del servicio.
        {"fecha_nacimiento": "31/12/1960"},
        # Errores del alta (fecha de ingreso, puesto) con los de la persona.
        {"fecha_alta": "2099-01-01"},
        {"puesto": "99999999"},
    ],
)
def test_errores_de_formulario_y_de_servicio_juntos(
    cliente: Client, empresa: Empresa, puesto: Puesto, cambios: dict[str, str]
) -> None:
    html = _errores(
        _alta(cliente, empresa, puesto, None, nombre_completo="Rosa", telefono="55123", **cambios)
    )
    for campo in ("nombre_completo", "telefono", *cambios):
        assert f'id="id_{campo}-e"' in html, campo


def test_fecha_alta_y_empresa_juntos(cliente: Client, empresa: Empresa, puesto: Puesto) -> None:
    Empresa.objects.filter(pk=empresa.pk).update(activa=False)
    lejos = servicio.hoy() + timedelta(days=servicio.DIAS_ADELANTE_ALTA + 1)
    html = _errores(_alta(cliente, empresa, puesto, None, fecha_alta=f"{lejos:%Y-%m-%d}"))
    assert 'id="id_empresa-e"' in html


def test_sin_describedby_vacio(cliente: Client, empleado: Empleado) -> None:
    for ruta in (ALTA, _datos_url(empleado.pk)):
        html = cliente.get(ruta).content.decode()
        assert 'aria-describedby=""' not in html and 'aria-describedby=" ' not in html


@pytest.mark.parametrize("nuevo", ["JUAN PÉREZ", "juan perez", "Pérez Juan"])
def test_sin_aviso_si_se_escribe_igual(cliente: Client, empleado: Empleado, nuevo: str) -> None:
    empleado.nombre_completo = "Juan Pérez"
    empleado.save()
    r = cliente.post(_datos_url(empleado.pk), _datos(empleado, nombre_completo=nuevo))
    html = cliente.get(r["Location"]).content.decode()
    assert "Datos guardados." in html and "nombre nuevo" not in html


def test_baja_de_ayer_en_el_centro_sigue_ocupando_el_nombre(
    cliente: Client, empresa: Empresa, puesto: Puesto, empleado: Empleado, monkeypatch: Any
) -> None:
    # 1 a. m. en el centro: en Tijuana todavía es "ayer" y la persona puede checar.
    from datetime import UTC, datetime

    ahora = datetime(2026, 12, 7, 7, 0, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: ahora)
    empleado.nombre_completo = "Juan Pérez García"
    empleado.fecha_baja = date(2026, 12, 6)
    empleado.save()
    assert servicio.hoy_mas_atrasado() == date(2026, 12, 6)
    assert servicio.nombre_repetido("juan perez garcia") == empleado
