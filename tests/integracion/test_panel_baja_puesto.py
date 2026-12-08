"""Panel, parte 7b2: baja, deshacer baja, cambio de puesto y "Cambios recientes"."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal import empleados as servicio
from asistencia.personal.models import AsignacionPuesto, Empleado, MovimientoEmpleado, Vacaciones
from asistencia.registros.models import Checada
from asistencia.registros.servicios import NombreNoEncontrado, identificar
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


def _url(e: Empleado, accion: str) -> str:
    return f"/panel/empleados/{e.pk}/{accion}/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_bajas", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def otro_puesto(puesto: Puesto) -> Puesto:
    return Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto 2", zona_horaria="America/Tijuana"
    )


def _checar(e: Empleado, disp: Dispositivo, fecha: date, tipo: str = "ENTRADA") -> Checada:
    zona = ZoneInfo(e.puesto.zona_horaria)
    return Checada.objects.create(
        empleado=e,
        dispositivo=disp,
        puesto=e.puesto,
        fuera_de_puesto=False,
        zona_horaria=str(zona),
        tipo=tipo,
        registrada_en=datetime.combine(fecha, time(8, 0), tzinfo=zona),
        fecha_local=fecha,
        id_solicitud=uuid.uuid4(),
    )


def _baja(c: Client, e: Empleado, fecha: date | str, motivo: str = "Renuncia voluntaria") -> Any:
    return c.post(_url(e, "baja"), {"fecha": str(fecha), "motivo": motivo})


def _errores(r: Any) -> str:
    assert r.status_code == 200
    html: str = r.content.decode()
    assert 'role="alert"' in html
    return html


# --- Acceso ---------------------------------------------------------------------


def test_solo_administradores(empleado: Empleado, otro_puesto: Puesto) -> None:
    anonimo = Client()
    for accion in ("baja", "deshacer-baja", "puesto"):
        assert anonimo.get(_url(empleado, accion)).status_code == 404
        r = anonimo.post(_url(empleado, accion), {"fecha": "2026-02-01", "motivo": "Algo"})
        assert r.status_code == 404
    empleado.refresh_from_db()
    assert empleado.fecha_baja is None and not MovimientoEmpleado.objects.exists()


def test_sin_csrf_se_rechaza(jefe: User, empleado: Empleado) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _baja(c, empleado, servicio.hoy()).status_code == 403


def test_persona_inexistente(cliente: Client) -> None:
    for accion in ("baja", "deshacer-baja", "puesto"):
        assert cliente.get(f"/panel/empleados/999999/{accion}/").status_code == 404


# --- Baja -----------------------------------------------------------------------------


def test_baja(cliente: Client, empleado: Empleado, jefe: User, dispositivo: Dispositivo) -> None:
    ayer = servicio.hoy() - timedelta(days=1)
    r = _baja(cliente, empleado, ayer, "  Renuncia   voluntaria ")
    assert r.status_code == 302 and r["Location"] == f"/panel/empleados/{empleado.pk}/"
    empleado.refresh_from_db()
    assert empleado.fecha_baja == ayer
    m = MovimientoEmpleado.objects.get(tipo="BAJA")
    assert (m.fecha, m.motivo, m.autor) == (ayer, "Renuncia voluntaria", jefe)
    b = Bitacora.objects.get(accion="EMPLEADO_BAJA")
    assert "Renuncia" not in str(b.detalle) and "Persona" not in str(b.detalle)
    html = cliente.get(r["Location"]).content.decode()
    assert "Baja guardada" in html and "Deshacer baja" in html
    # Ya no la reconoce el celular.
    with pytest.raises(NombreNoEncontrado):
        identificar(dispositivo, empleado.nombre_completo)


def test_doble_envio_guarda_una(cliente: Client, empleado: Empleado) -> None:
    hoy = servicio.hoy()
    assert _baja(cliente, empleado, hoy).status_code == 302
    r = _baja(cliente, empleado, hoy)
    assert r.status_code == 302
    assert "ya estaba guardada" in cliente.get(r["Location"]).content.decode()
    assert MovimientoEmpleado.objects.filter(tipo="BAJA").count() == 1


def test_baja_con_otra_fecha_cuando_ya_tiene_baja(cliente: Client, empleado: Empleado) -> None:
    hoy = servicio.hoy()
    _baja(cliente, empleado, hoy)
    html = _errores(_baja(cliente, empleado, hoy - timedelta(days=1)))
    assert "deshaz la baja" in html
    assert MovimientoEmpleado.objects.filter(tipo="BAJA").count() == 1


@pytest.mark.parametrize(
    ("fecha", "motivo", "campo"),
    [
        ("2025-12-31", "Renuncia", "fecha"),  # antes del ingreso
        ("2099-01-01", "Renuncia", "fecha"),
        ("31/12/2026", "Renuncia", "fecha"),
        ("\uff12\uff10\uff12\uff16-\uff10\uff12-\uff10\uff11", "Renuncia", "fecha"),
        ("", "Renuncia", "fecha"),
        ("2026-02-01", "", "motivo"),
        ("2026-02-01", "12", "motivo"),
        ("2026-02-01", "​​", "motivo"),
        ("2026-02-01", "a" * 201, "motivo"),
        ("2026-02-01", "x\x00y", "motivo"),
    ],
)
def test_baja_invalida(
    cliente: Client, empleado: Empleado, fecha: str, motivo: str, campo: str
) -> None:
    html = _errores(_baja(cliente, empleado, fecha, motivo))
    assert f'id="id_{campo}-e"' in html
    empleado.refresh_from_db()
    assert empleado.fecha_baja is None


def test_baja_con_fecha_y_motivo_mal_marca_los_dos(cliente: Client, empleado: Empleado) -> None:
    html = _errores(_baja(cliente, empleado, "2025-12-31", "12"))
    assert 'id="id_fecha-e"' in html and 'id="id_motivo-e"' in html


def test_baja_con_checadas_despues(
    cliente: Client, empleado: Empleado, dispositivo: Dispositivo
) -> None:
    hoy = servicio.hoy()
    _checar(empleado, dispositivo, hoy)
    html = _errores(_baja(cliente, empleado, hoy - timedelta(days=1)))
    assert "tiene checadas después de esa fecha" in html
    # El mismo día sí: es su último día.
    assert _baja(cliente, empleado, hoy).status_code == 302


def test_baja_con_vacaciones_despues(cliente: Client, empleado: Empleado, jefe: User) -> None:
    hoy = servicio.hoy()
    Vacaciones.objects.create(
        empleado=empleado,
        primer_dia=hoy + timedelta(days=3),
        ultimo_dia=hoy + timedelta(days=5),
        autor=jefe,
    )
    assert "vacaciones" in _errores(_baja(cliente, empleado, hoy))


def test_get_con_baja_lleva_a_deshacer(cliente: Client, empleado: Empleado) -> None:
    _baja(cliente, empleado, servicio.hoy())
    assert cliente.get(_url(empleado, "baja"))["Location"] == _url(empleado, "deshacer-baja")


# --- Deshacer baja ------------------------------------------------------------------------


def test_deshacer_baja(
    cliente: Client, empleado: Empleado, jefe: User, dispositivo: Dispositivo
) -> None:
    ayer = servicio.hoy() - timedelta(days=1)
    _baja(cliente, empleado, ayer)
    r = cliente.post(_url(empleado, "deshacer-baja"), {"motivo": "Se equivocaron de persona"})
    assert r.status_code == 302
    empleado.refresh_from_db()
    assert empleado.fecha_baja is None
    m = MovimientoEmpleado.objects.get(tipo="BAJA_DESHECHA")
    assert (m.fecha, m.motivo, m.autor) == (ayer, "Se equivocaron de persona", jefe)
    assert Bitacora.objects.filter(accion="EMPLEADO_BAJA_DESHECHA").count() == 1
    assert identificar(dispositivo, empleado.nombre_completo).nombre == empleado.nombre_completo
    # Doble envío.
    r = cliente.post(_url(empleado, "deshacer-baja"), {"motivo": "Se equivocaron de persona"})
    assert "ya estaba deshecha" in cliente.get(r["Location"]).content.decode()
    assert MovimientoEmpleado.objects.filter(tipo="BAJA_DESHECHA").count() == 1


def test_deshacer_sin_baja(cliente: Client, empleado: Empleado) -> None:
    assert cliente.get(_url(empleado, "deshacer-baja")).status_code == 302
    html = _errores(cliente.post(_url(empleado, "deshacer-baja"), {"motivo": "Por error"}))
    assert "No tiene baja" in html


def test_deshacer_sin_motivo(cliente: Client, empleado: Empleado) -> None:
    _baja(cliente, empleado, servicio.hoy())
    html = _errores(cliente.post(_url(empleado, "deshacer-baja"), {"motivo": "  "}))
    assert 'id="id_motivo-e"' in html
    empleado.refresh_from_db()
    assert empleado.fecha_baja is not None


def test_deshacer_baja_con_el_nombre_ya_ocupado(
    cliente: Client, empleado: Empleado, puesto: Puesto
) -> None:
    # D-118: al volver, no puede chocar con alguien activo con su nombre.
    _baja(cliente, empleado, servicio.hoy() - timedelta(days=2))
    Empleado.objects.create(
        nombre_completo="FICTICIA uno Persona",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
    )
    html = _errores(cliente.post(_url(empleado, "deshacer-baja"), {"motivo": "Regresa al puesto"}))
    assert "mismo nombre completo" in html
    empleado.refresh_from_db()
    assert empleado.fecha_baja is not None


# --- Cambio de puesto -------------------------------------------------------------------------


def _puesto(
    c: Client, e: Empleado, p: Puesto | str, desde: date | str, motivo: str = "Rotación"
) -> Any:
    return c.post(
        _url(e, "puesto"),
        {
            "puesto": str(p.pk if isinstance(p, Puesto) else p),
            "desde": str(desde),
            "motivo": motivo,
        },
    )


def test_cambio_de_puesto(
    cliente: Client, empleado: Empleado, puesto: Puesto, otro_puesto: Puesto, jefe: User
) -> None:
    desde = servicio.hoy() - timedelta(days=3)
    r = _puesto(cliente, empleado, otro_puesto, desde)
    assert r.status_code == 302
    empleado.refresh_from_db()
    assert empleado.puesto == otro_puesto
    # Sin historial previo (datos sembrados): primero su puesto desde el ingreso.
    historial = list(
        AsignacionPuesto.objects.filter(empleado=empleado)
        .order_by("vigente_desde")
        .values_list("puesto_id", "vigente_desde")
    )
    assert historial == [(puesto.pk, empleado.fecha_alta), (otro_puesto.pk, desde)]
    assert servicio.puesto_en(empleado, desde - timedelta(days=1)) == puesto
    assert servicio.puesto_en(empleado, desde) == otro_puesto
    b = Bitacora.objects.get(accion="EMPLEADO_PUESTO")
    assert b.detalle == {"antes": puesto.pk, "despues": otro_puesto.pk, "desde": desde.isoformat()}
    assert MovimientoEmpleado.objects.get(tipo="CAMBIO_PUESTO").motivo == "Rotación"
    # Doble envío.
    r = _puesto(cliente, empleado, otro_puesto, desde)
    assert "ya estaba guardado" in cliente.get(r["Location"]).content.decode()
    assert AsignacionPuesto.objects.filter(empleado=empleado).count() == 2


def test_cambio_a_una_fecha_anterior_al_ultimo_no_cambia_el_actual(
    cliente: Client, empleado: Empleado, puesto: Puesto, otro_puesto: Puesto
) -> None:
    hoy = servicio.hoy()
    _puesto(cliente, empleado, otro_puesto, hoy - timedelta(days=2))
    tercero = Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto 3", zona_horaria="America/Mexico_City"
    )
    assert _puesto(cliente, empleado, tercero, hoy - timedelta(days=10)).status_code == 302
    empleado.refresh_from_db()
    assert empleado.puesto == otro_puesto
    assert servicio.puesto_en(empleado, hoy - timedelta(days=5)) == tercero


@pytest.mark.parametrize(
    ("p", "desde", "campo"),
    [
        ("99999999", None, "puesto"),
        ("abc", None, "puesto"),
        ("", None, "puesto"),
        (None, "2099-01-01", "desde"),
        (None, "2025-12-31", "desde"),
        (None, "1/2/2026", "desde"),
    ],
)
def test_cambio_invalido(
    cliente: Client,
    empleado: Empleado,
    otro_puesto: Puesto,
    p: str | None,
    desde: str | None,
    campo: str,
) -> None:
    elegido = otro_puesto if p is None else p
    r = _puesto(cliente, empleado, elegido, desde or str(servicio.hoy()))
    assert f'id="id_{campo}-e"' in _errores(r)
    assert not AsignacionPuesto.objects.exists()


def test_cambio_a_puesto_inactivo_o_al_mismo(
    cliente: Client, empleado: Empleado, puesto: Puesto, otro_puesto: Puesto
) -> None:
    assert "ya estaba en ese puesto" in _errores(_puesto(cliente, empleado, puesto, servicio.hoy()))
    Puesto.objects.filter(pk=otro_puesto.pk).update(activo=False)
    assert 'id="id_puesto-e"' in _errores(_puesto(cliente, empleado, otro_puesto, servicio.hoy()))
    assert not AsignacionPuesto.objects.exists()


def test_cambio_despues_de_la_baja(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto
) -> None:
    hoy = servicio.hoy()
    _baja(cliente, empleado, hoy - timedelta(days=3))
    assert "tiene baja desde" in _errores(_puesto(cliente, empleado, otro_puesto, hoy))


def test_checadas_conservan_su_puesto(
    cliente: Client,
    empleado: Empleado,
    puesto: Puesto,
    otro_puesto: Puesto,
    dispositivo: Dispositivo,
) -> None:
    hoy = servicio.hoy()
    c = _checar(empleado, dispositivo, hoy - timedelta(days=5))
    _puesto(cliente, empleado, otro_puesto, hoy - timedelta(days=10))
    c.refresh_from_db()
    assert c.puesto == puesto


# --- Cambios recientes y movimientos ------------------------------------------------------------


def test_cambios_recientes_en_el_inicio(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto
) -> None:
    html = cliente.get("/panel/").content.decode()
    assert "Cambios recientes" in html and "Sin altas, bajas ni cambios" in html
    hoy = servicio.hoy()
    _puesto(cliente, empleado, otro_puesto, hoy, "Cambio <b>urgente</b>")
    _baja(cliente, empleado, hoy, "Renuncia")
    html = cliente.get("/panel/").content.decode()
    assert html.count(f'href="/panel/empleados/{empleado.pk}/"') >= 2
    assert '<span class="tipo-cambio">Cambio de puesto</span>' in html
    assert '<span class="tipo-cambio">Baja</span>' in html and "admin_bajas" in html
    assert "<b>urgente</b>" not in html and "&lt;b&gt;urgente" in html


def test_cambios_viejos_no_salen(cliente: Client, empleado: Empleado, jefe: User) -> None:
    from django.utils import timezone

    MovimientoEmpleado.objects.create(
        empleado=empleado,
        tipo="ALTA",
        fecha=empleado.fecha_alta,
        autor=jefe,
        creada_en=timezone.now() - timedelta(days=8),
    )
    assert "Sin altas, bajas ni cambios" in cliente.get("/panel/").content.decode()


def test_movimientos_en_el_panel_del_empleado(cliente: Client, empleado: Empleado) -> None:
    cliente.post(
        f"/panel/empleados/{empleado.pk}/datos/",
        {
            "nombre_completo": empleado.nombre_completo,
            "tipo": empleado.tipo,
            "telefono": "5598765432",
            "fecha_nacimiento": "",
            "genero": empleado.genero,
        },
    )
    html = cliente.get(f"/panel/empleados/{empleado.pk}/").content.decode()
    assert "Movimientos" in html and "Cambió: teléfono" in html


def test_fecha_mal_escrita_y_motivo_mal_marca_los_dos(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto
) -> None:
    # El formulario rechaza la fecha antes que el servicio: el motivo también se revisa.
    html = _errores(_baja(cliente, empleado, "1/2/2026", "12"))
    assert 'id="id_fecha-e"' in html and 'id="id_motivo-e"' in html
    html = _errores(_puesto(cliente, empleado, "abc", servicio.hoy(), "  "))
    assert 'id="id_puesto-e"' in html and 'id="id_motivo-e"' in html


# --- Revisión independiente de la 7b2 (D-120) ----------------------------------------


def test_cambio_de_puesto_no_acepta_manana_en_ninguna_zona(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto, monkeypatch: Any
) -> None:
    # 23:30 del 07/12 en el centro: en Cancún ya es 08/12, en el centro todavía no.
    ahora = datetime(2026, 12, 8, 5, 30, tzinfo=ZoneInfo("UTC"))
    monkeypatch.setattr("django.utils.timezone.now", lambda: ahora)
    r = _puesto(cliente, empleado, otro_puesto, date(2026, 12, 8))
    assert 'id="id_desde-e"' in _errores(r)
    empleado.refresh_from_db()
    assert empleado.puesto != otro_puesto and not AsignacionPuesto.objects.exists()


def test_registro_manual_en_el_puesto_de_ese_dia_no_es_fuera_de_puesto(
    empleado: Empleado, puesto: Puesto, otro_puesto: Puesto, jefe: User
) -> None:
    from django.utils import timezone

    from asistencia.dominio.jornada import TipoChecada
    from asistencia.registros.manual import revisar_registro

    hoy = servicio.hoy()
    servicio.cambiar_puesto(empleado.pk, otro_puesto.pk, hoy - timedelta(days=2), "Rotación", jefe)
    hace_diez = hoy - timedelta(days=10)
    previa = revisar_registro(
        empleado.pk,
        puesto.pk,
        hace_diez,
        TipoChecada.ENTRADA,
        time(8, 0),
        "Caseta norte",
        timezone.now(),
    )
    assert previa.fuera_de_puesto is False
    previa = revisar_registro(
        empleado.pk,
        otro_puesto.pk,
        hace_diez,
        TipoChecada.ENTRADA,
        time(8, 0),
        "Caseta norte",
        timezone.now(),
    )
    assert previa.fuera_de_puesto is True


def test_baja_antes_de_un_cambio_de_puesto(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto
) -> None:
    hoy = servicio.hoy()
    _puesto(cliente, empleado, otro_puesto, hoy - timedelta(days=1))
    html = _errores(_baja(cliente, empleado, hoy - timedelta(days=3)))
    assert "tiene un cambio de puesto desde" in html
    assert _baja(cliente, empleado, hoy - timedelta(days=1)).status_code == 302


def test_con_baja_futura_se_puede_cambiar_de_puesto(
    cliente: Client, empleado: Empleado, otro_puesto: Puesto
) -> None:
    hoy = servicio.hoy()
    _baja(cliente, empleado, hoy + timedelta(days=20))
    html = cliente.get(f"/panel/empleados/{empleado.pk}/").content.decode()
    assert "Cambiar de puesto" in html and "Deshacer baja" in html
    assert _puesto(cliente, empleado, otro_puesto, hoy).status_code == 302
    # Con baja pasada, ya no.
    otro = Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=otro_puesto,
        fecha_alta=date(2026, 1, 1),
        fecha_baja=date(2026, 2, 1),
    )
    assert "Cambiar de puesto" not in cliente.get(f"/panel/empleados/{otro.pk}/").content.decode()


def test_cambio_con_fecha_anterior_al_ultimo_avisa_hasta_cuando(
    cliente: Client, empleado: Empleado, puesto: Puesto, otro_puesto: Puesto
) -> None:
    hoy = servicio.hoy()
    _puesto(cliente, empleado, otro_puesto, hoy - timedelta(days=2))
    tercero = Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto 3", zona_horaria="America/Mexico_City"
    )
    r = _puesto(cliente, empleado, tercero, hoy - timedelta(days=10))
    html = cliente.get(r["Location"]).content.decode()
    assert f"Vale hasta el día anterior al {hoy - timedelta(days=2):%d/%m/%Y}" in html
    assert "Puesto 2" in html


def test_puesto_inactivo_en_el_servicio(
    empleado: Empleado, otro_puesto: Puesto, jefe: User
) -> None:
    Puesto.objects.filter(pk=otro_puesto.pk).update(activo=False)
    with pytest.raises(servicio.DatosInvalidos) as ex:
        servicio.cambiar_puesto(empleado.pk, otro_puesto.pk, servicio.hoy(), "Rotación", jefe)
    assert "puesto" in ex.value.errores


def test_baja_con_registro_manual_despues(
    cliente: Client, empleado: Empleado, dispositivo: Dispositivo, jefe: User
) -> None:
    from django.utils import timezone

    from asistencia.dominio.jornada import TipoChecada
    from asistencia.registros.manual import registrar_manual

    hoy = servicio.hoy()
    ayer = hoy - timedelta(days=1)
    registrar_manual(
        empleado.pk,
        empleado.puesto_id,
        ayer,
        TipoChecada.ENTRADA,
        time(8, 0),
        "Caseta norte",
        "Olvidó checar",
        jefe,
        timezone.now(),
    )
    html = _errores(_baja(cliente, empleado, hoy - timedelta(days=2)))
    assert f"la primera, el {ayer:%d/%m/%Y}" in html


def test_motivo_explica_las_tres_letras(cliente: Client, empleado: Empleado) -> None:
    assert "3 letras" in _errores(_baja(cliente, empleado, servicio.hoy(), "sí"))
