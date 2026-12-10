"""Panel, parte 5a: vacaciones y correcciones desde el panel del empleado."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.panel import acciones, views
from asistencia.personal.models import AsignacionHorario, Empleado, Horario, Vacaciones
from asistencia.personal.servicios import registrar_vacaciones, vigentes
from asistencia.registros.correcciones import (
    CAMBIO_EN_EL_DIA,
    HORA_INEXISTENTE,
    HORA_REPETIDA,
    SIN_CAMBIO,
    anular,
    checadas_del_dia,
    version_del_dia,
)
from asistencia.registros.models import Checada, Correccion
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
LUNES = date(2026, 11, 23)
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún.
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)


class _Reloj:
    @staticmethod
    def now() -> datetime:
        return AHORA


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, "timezone", _Reloj)
    monkeypatch.setattr(acciones, "timezone", _Reloj)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_acciones", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


def _empleado(puesto: Puesto, empresa: Empresa, nombre: str) -> Empleado:
    e = Empleado.objects.create(
        nombre_completo=nombre,
        tipo="GUARDIA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=date(2026, 1, 1),
    )
    horario = Horario.objects.create(
        nombre=f"Siete {nombre}", hora_entrada=time(7), duracion_min=480
    )
    AsignacionHorario.objects.create(empleado=e, horario=horario, vigente_desde=date(2026, 1, 1))
    return e


def _checar(
    e: Empleado,
    dispositivo: Dispositivo,
    tipo: str,
    fecha: date,
    h: int,
    zona: str = "America/Cancun",
) -> Checada:
    return Checada.objects.create(
        empleado=e,
        dispositivo=dispositivo,
        puesto=e.puesto,
        fuera_de_puesto=zona != "America/Cancun",
        zona_horaria=zona,
        tipo=tipo,
        registrada_en=datetime.combine(fecha, time(h), tzinfo=ZoneInfo(zona)),
        fecha_local=fecha,
        id_solicitud=uuid.uuid4(),
    )


@pytest.fixture
def ana(puesto: Puesto, empresa: Empresa) -> Empleado:
    return _empleado(puesto, empresa, "Ana Correccion Ficticia")


@pytest.fixture
def jornada(ana: Empleado, dispositivo: Dispositivo) -> dict[str, Checada]:
    return {
        t: _checar(ana, dispositivo, t, LUNES, h)
        for t, h in [("ENTRADA", 7), ("SALIDA_COMIDA", 12), ("REGRESO_COMIDA", 13), ("SALIDA", 15)]
    }


def _version(e: Empleado, fecha: date = LUNES) -> str:
    return version_del_dia(checadas_del_dia(e, fecha))


def _corregir(
    cliente: Client,
    e: Empleado,
    fecha: date = LUNES,
    campos: dict[str, str] | None = None,
    **extra: str,
) -> str:
    """Al guardar se manda la versión del día que se vio, como hace la confirmación."""
    datos = {**(campos or {}), **extra}
    if datos.get("paso") == "guardar":
        datos.setdefault("version", _version(e, fecha))
    r = cliente.post(f"/panel/empleados/{e.pk}/corregir/?fecha={fecha.isoformat()}", datos)
    assert r.status_code in (200, 302)
    return r.content.decode()


# Acceso


@pytest.mark.parametrize("sufijo", ["vacaciones/", "corregir/?fecha=2026-11-23", "cancelar"])
def test_acciones_exigen_administrador(jefe: User, ana: Empleado, sufijo: str) -> None:
    if sufijo == "cancelar":
        v = registrar_vacaciones(ana.pk, date(2026, 12, 1), date(2026, 12, 5), jefe)
        sufijo = f"vacaciones/{v.pk}/cancelar/"
    ruta = f"/panel/empleados/{ana.pk}/{sufijo}"
    assert Client().get(ruta).status_code == 404
    assert Client().post(ruta).status_code == 404
    parcial = Client()
    parcial.force_login(jefe)
    assert parcial.get(ruta).status_code == 302
    assert not Correccion.objects.exists()
    assert vigentes().count() == Vacaciones.objects.count()  # nada cancelado


def test_guardar_exige_csrf(jefe: User, ana: Empleado, jornada: dict[str, Checada]) -> None:
    v = registrar_vacaciones(ana.pk, date(2026, 12, 1), date(2026, 12, 5), jefe)
    estricto = cliente_verificado(jefe)
    estricto.handler.enforce_csrf_checks = True
    base = f"/panel/empleados/{ana.pk}/"
    for ruta, datos in [
        ("vacaciones/", {"primer_dia": "2026-12-10", "ultimo_dia": "2026-12-11"}),
        (f"vacaciones/{v.pk}/cancelar/", {}),
        (
            "corregir/?fecha=2026-11-23",
            {
                "paso": "guardar",
                "version": _version(ana),
                "checada": str(jornada["SALIDA"].pk),
                "accion": "ANULAR",
                "motivo": "Sin token",
            },
        ),
    ]:
        assert estricto.post(base + ruta, datos).status_code == 403
    assert Vacaciones.objects.count() == 1 and vigentes().count() == 1
    assert not Correccion.objects.exists()


def test_empleado_inexistente(cliente: Client) -> None:
    assert cliente.get("/panel/empleados/999999/vacaciones/").status_code == 404
    assert cliente.get("/panel/empleados/999999/corregir/?fecha=2026-11-23").status_code == 404


# Vacaciones


def test_registrar_vacaciones(cliente: Client, ana: Empleado, jefe: User) -> None:
    assert (
        "Guardar vacaciones"
        in cliente.get(f"/panel/empleados/{ana.pk}/vacaciones/").content.decode()
    )
    r = cliente.post(
        f"/panel/empleados/{ana.pk}/vacaciones/",
        {"primer_dia": "2026-12-01", "ultimo_dia": "2026-12-05"},
        follow=True,
    )
    v = vigentes().get(empleado=ana)
    assert (v.primer_dia, v.ultimo_dia, v.autor) == (date(2026, 12, 1), date(2026, 12, 5), jefe)
    html = r.content.decode()
    assert "Vacaciones guardadas" in html and "Del 1 dic al 5 dic" in html
    assert Bitacora.objects.filter(accion="VACACIONES_REGISTRADAS", actor=jefe).count() == 1


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        ({"primer_dia": "2026-12-05", "ultimo_dia": "2026-12-01"}, "posterior al primer día"),
        ({"primer_dia": "", "ultimo_dia": "2026-12-01"}, "pon el primer día"),
        ({"primer_dia": "05/12/2026", "ultimo_dia": "2026-12-06"}, "la fecha no es válida"),
        ({"primer_dia": "1999-01-01", "ultimo_dia": "1999-01-02"}, "fuera del rango"),
        (
            {"primer_dia": "2025-12-01", "ultimo_dia": "2025-12-02"},
            "anterior a la fecha de ingreso",
        ),
    ],
)
def test_vacaciones_invalidas(
    cliente: Client, ana: Empleado, datos: dict[str, str], mensaje: str
) -> None:
    r = cliente.post(f"/panel/empleados/{ana.pk}/vacaciones/", datos)
    assert r.status_code == 200
    assert mensaje in r.content.decode()
    assert not Vacaciones.objects.exists()


def test_vacaciones_cruzadas(cliente: Client, ana: Empleado, jefe: User) -> None:
    registrar_vacaciones(ana.pk, date(2026, 12, 1), date(2026, 12, 5), jefe)
    r = cliente.post(
        f"/panel/empleados/{ana.pk}/vacaciones/",
        {"primer_dia": "2026-12-04", "ultimo_dia": "2026-12-08"},
    )
    assert "Se cruzan con otras vacaciones" in r.content.decode()
    assert Vacaciones.objects.count() == 1


def test_doble_envio_de_vacaciones(cliente: Client, ana: Empleado) -> None:
    datos = {"primer_dia": "2026-12-01", "ultimo_dia": "2026-12-05"}
    ruta = f"/panel/empleados/{ana.pk}/vacaciones/"
    cliente.post(ruta, datos)
    html = cliente.post(ruta, datos, follow=True).content.decode()
    assert "Esas vacaciones ya estaban guardadas" in html
    assert "Se cruzan" not in html and Vacaciones.objects.count() == 1


def test_cancelar_vacaciones(cliente: Client, ana: Empleado, jefe: User) -> None:
    v = registrar_vacaciones(ana.pk, date(2026, 12, 1), date(2026, 12, 5), jefe)
    ruta = f"/panel/empleados/{ana.pk}/vacaciones/{v.pk}/cancelar/"
    assert "¿Cancelar estas vacaciones?" in cliente.get(ruta).content.decode()
    assert vigentes().filter(pk=v.pk).exists()  # el GET no cancela
    html = cliente.post(ruta, follow=True).content.decode()
    assert "Vacaciones canceladas" in html
    assert not vigentes().filter(pk=v.pk).exists()
    assert Vacaciones.objects.filter(pk=v.pk).exists()  # el registro se conserva
    assert cliente.post(ruta).status_code == 404  # ya no es vigente


def test_no_se_cancelan_vacaciones_de_otro(
    cliente: Client, ana: Empleado, jefe: User, puesto: Puesto, empresa: Empresa
) -> None:
    otro = _empleado(puesto, empresa, "Otro Ficticio")
    v = registrar_vacaciones(otro.pk, date(2026, 12, 1), date(2026, 12, 5), jefe)
    r = cliente.post(f"/panel/empleados/{ana.pk}/vacaciones/{v.pk}/cancelar/")
    assert r.status_code == 404
    assert vigentes().filter(pk=v.pk).exists()


def test_panel_del_empleado_ofrece_las_acciones(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada], jefe: User
) -> None:
    v = registrar_vacaciones(ana.pk, date(2026, 11, 26), date(2026, 11, 27), jefe)
    html = cliente.get(f"/panel/empleados/{ana.pk}/", {"mes": "2026-11"}).content.decode()
    assert f"/panel/empleados/{ana.pk}/vacaciones/" in html
    assert f"/panel/empleados/{ana.pk}/vacaciones/{v.pk}/cancelar/" in html
    assert f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23" in html
    # Un día sin checadas no se corrige (hace falta registro manual, parte 5b).
    assert "corregir/?fecha=2026-11-24" not in html


# Correcciones


@pytest.mark.parametrize("fecha", ["", "ayer", "2026-02-30", "2019-12-31", "2026-11-27"])
def test_corregir_fecha_no_valida(cliente: Client, ana: Empleado, fecha: str) -> None:
    assert cliente.get(f"/panel/empleados/{ana.pk}/corregir/?fecha={fecha}").status_code == 404


def test_formulario_muestra_las_checadas_del_dia(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada]
) -> None:
    html = cliente.get(f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23").content.decode()
    assert "Entrada: 7:00 a.m." in html and "Salida: 3:00 p.m." in html
    assert "Revisar corrección" in html


def test_ajustar_hora_pide_confirmacion_y_guarda(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada], jefe: User
) -> None:
    entrada = jornada["ENTRADA"]
    datos = {
        "checada": str(entrada.pk),
        "accion": "AJUSTAR_HORA",
        "hora": "06:50",
        "motivo": "El celular tardó en abrir",
    }
    html = _corregir(cliente, ana, paso="revisar", campos=datos)
    assert "¿Guardar esta corrección?" in html and "Ajustar la hora a 6:50 a.m." in html
    assert not Correccion.objects.exists()  # revisar no guarda
    assert f'name="version" value="{_version(ana)}"' in html
    r = cliente.post(
        f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23",
        {"paso": "guardar", "version": _version(ana), **datos},
        follow=True,
    )
    k = Correccion.objects.get()
    assert (k.accion, k.checada_id, k.autor) == ("AJUSTAR_HORA", entrada.pk, jefe)
    assert k.instante_corregido == datetime(2026, 11, 23, 6, 50, tzinfo=CANCUN)
    assert k.motivo == "El celular tardó en abrir"
    # La original no cambia.
    entrada.refresh_from_db()
    assert entrada.registrada_en == datetime(2026, 11, 23, 7, tzinfo=CANCUN)
    bit = Bitacora.objects.get(accion="CHECADA_AJUSTADA")
    assert bit.actor == jefe and "motivo" not in bit.detalle
    html = r.content.decode()
    assert "Corrección guardada" in html
    lunes = html.split("Lunes 23 de noviembre</td>", 1)[1].split("</tr>", 1)[0]
    assert "6:50 a.m." in lunes and "Corregida" in lunes


@pytest.mark.parametrize(
    ("tipo", "hora", "mensaje"),
    [
        ("ENTRADA", "12:30", "No respeta el orden"),
        ("SALIDA", "13:00", "No respeta el orden"),
        ("ENTRADA", "", "pon la hora correcta"),
    ],
)
def test_ajuste_rechazado(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada], tipo: str, hora: str, mensaje: str
) -> None:
    for paso in ("revisar", "guardar"):
        html = _corregir(
            cliente,
            ana,
            paso=paso,
            checada=str(jornada[tipo].pk),
            accion="AJUSTAR_HORA",
            hora=hora,
            motivo="Prueba de orden",
        )
        assert mensaje in html
    assert not Correccion.objects.exists()


def test_ajuste_a_una_hora_futura(cliente: Client, ana: Empleado, dispositivo: Dispositivo) -> None:
    hoy = date(2026, 11, 25)
    entrada = _checar(ana, dispositivo, "ENTRADA", hoy, 7)
    html = _corregir(
        cliente,
        ana,
        hoy,
        paso="guardar",
        checada=str(entrada.pk),
        accion="AJUSTAR_HORA",
        hora="17:00",
        motivo="Hora futura",
    )
    assert "Esa hora todavía no llega" in html
    assert not Correccion.objects.exists()


def test_anular(cliente: Client, ana: Empleado, jornada: dict[str, Checada], jefe: User) -> None:
    datos = {
        "checada": str(jornada["ENTRADA"].pk),
        "accion": "ANULAR",
        "motivo": "Se checó por error",
    }
    assert "Hay checadas posteriores" in _corregir(cliente, ana, paso="guardar", campos=datos)
    assert not Correccion.objects.exists()
    salida = {
        "checada": str(jornada["SALIDA"].pk),
        "accion": "ANULAR",
        "motivo": "Se checó por error",
    }
    assert "Anular no se puede deshacer" in _corregir(cliente, ana, paso="revisar", campos=salida)
    _corregir(cliente, ana, paso="guardar", campos=salida)
    k = Correccion.objects.get()
    assert (k.accion, k.checada_id, k.instante_corregido) == ("ANULAR", jornada["SALIDA"].pk, None)
    assert Bitacora.objects.filter(accion="CHECADA_ANULADA", actor=jefe).count() == 1
    assert Checada.objects.filter(pk=jornada["SALIDA"].pk).exists()
    # Ya anulada: no se ofrece ni se acepta otra vez.
    html = cliente.get(f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23").content.decode()
    assert 'value="' + str(jornada["SALIDA"].pk) + '"' not in html and "Anulada" in html
    _corregir(cliente, ana, paso="guardar", campos=salida)
    assert Correccion.objects.count() == 1


def test_no_se_corrige_la_checada_de_otro(
    cliente: Client,
    ana: Empleado,
    jornada: dict[str, Checada],
    puesto: Puesto,
    empresa: Empresa,
    dispositivo: Dispositivo,
) -> None:
    otro = _empleado(puesto, empresa, "Bruno Ajeno Ficticio")
    ajena = _checar(otro, dispositivo, "ENTRADA", LUNES, 7)
    html = _corregir(
        cliente, ana, paso="guardar", checada=str(ajena.pk), accion="ANULAR", motivo="Intento ajeno"
    )
    assert "elige una de las checadas de la lista" in html  # no está entre las de Ana
    assert not Correccion.objects.exists()


@pytest.mark.parametrize(
    ("motivo", "mensaje"),
    [
        ("", "explica el motivo."),
        ("  ", "explica el motivo."),
        ("o k", "Explica el motivo con al menos una palabra."),
        ("a b c d", "Explica el motivo con al menos una palabra."),
        ("\u200b\u200b\u200b", "Explica el motivo con al menos una palabra."),
        ("___", "Explica el motivo con al menos una palabra."),
        ("x" * 301, "a lo más 300 caracteres"),
    ],
)
def test_motivo_obligatorio(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada], motivo: str, mensaje: str
) -> None:
    html = _corregir(
        cliente,
        ana,
        paso="guardar",
        checada=str(jornada["SALIDA"].pk),
        accion="ANULAR",
        motivo=motivo,
    )
    assert mensaje in html
    assert not Correccion.objects.exists()


def test_cambiar_algo_conserva_lo_escrito(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada]
) -> None:
    html = _corregir(
        cliente,
        ana,
        paso="editar",
        checada=str(jornada["SALIDA"].pk),
        accion="AJUSTAR_HORA",
        hora="15:30",
        motivo="Se quedó más tiempo",
    )
    assert (
        "Revisar corrección" in html and "Se quedó más tiempo" in html and 'value="15:30"' in html
    )
    assert 'class="error"' not in html and not Correccion.objects.exists()


def test_nombres_y_motivos_se_escapan(
    cliente: Client, puesto: Puesto, empresa: Empresa, dispositivo: Dispositivo
) -> None:
    e = _empleado(puesto, empresa, "<img src=x onerror=alert(1)> Ficticio")
    c = _checar(e, dispositivo, "ENTRADA", LUNES, 7)
    html = _corregir(
        cliente, e, paso="revisar", checada=str(c.pk), accion="ANULAR", motivo="<script>x</script>"
    )
    assert "<script>x" not in html and "<img src=x" not in html


# Revisión independiente de la parte 5a (2026-12-03)


def test_doble_envio_guarda_una_sola_correccion(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada]
) -> None:
    datos = {
        "paso": "guardar",
        "version": _version(ana),
        "checada": str(jornada["ENTRADA"].pk),
        "accion": "AJUSTAR_HORA",
        "hora": "06:50",
        "motivo": "Doble clic",
    }
    _corregir(cliente, ana, campos=datos)
    assert CAMBIO_EN_EL_DIA in _corregir(cliente, ana, campos=datos)
    assert Correccion.objects.count() == 1
    assert Bitacora.objects.filter(accion="CHECADA_AJUSTADA").count() == 1


def test_no_guarda_si_el_dia_cambio_mientras_revisaba(
    cliente: Client, ana: Empleado, jornada: dict[str, Checada], jefe: User
) -> None:
    vista = _version(ana)
    anular(ana.pk, jornada["SALIDA"].pk, "Otro administrador", jefe)
    html = _corregir(
        cliente,
        ana,
        paso="guardar",
        version=vista,
        checada=str(jornada["REGRESO_COMIDA"].pk),
        accion="AJUSTAR_HORA",
        hora="13:10",
        motivo="Ajuste sobre lo que vi",
    )
    assert CAMBIO_EN_EL_DIA in html
    assert Correccion.objects.count() == 1


def test_ajuste_sin_cambio(cliente: Client, ana: Empleado, jornada: dict[str, Checada]) -> None:
    html = _corregir(
        cliente,
        ana,
        paso="revisar",
        checada=str(jornada["ENTRADA"].pk),
        accion="AJUSTAR_HORA",
        hora="07:00",
        motivo="Misma hora",
    )
    assert SIN_CAMBIO in html and not Correccion.objects.exists()


@pytest.mark.parametrize(
    ("fecha", "hora", "mensaje"),
    [
        (date(2026, 3, 8), "02:30", HORA_INEXISTENTE),  # Tijuana adelanta el reloj
        (date(2026, 11, 1), "01:30", HORA_REPETIDA),  # Tijuana lo atrasa
    ],
)
def test_horario_de_verano(
    cliente: Client,
    ana: Empleado,
    dispositivo: Dispositivo,
    fecha: date,
    hora: str,
    mensaje: str,
) -> None:
    entrada = _checar(ana, dispositivo, "ENTRADA", fecha, 7, zona="America/Tijuana")
    html = _corregir(
        cliente,
        ana,
        fecha,
        paso="revisar",
        checada=str(entrada.pk),
        accion="AJUSTAR_HORA",
        hora=hora,
        motivo="Cambio de horario",
    )
    assert mensaje in html and not Correccion.objects.exists()


def test_la_hora_va_en_la_zona_de_la_checada(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo
) -> None:
    # Ana es de un puesto en Cancún, pero checó en Tijuana.
    entrada = _checar(ana, dispositivo, "ENTRADA", LUNES, 7, zona="America/Tijuana")
    html = _corregir(
        cliente,
        ana,
        paso="revisar",
        checada=str(entrada.pk),
        accion="AJUSTAR_HORA",
        hora="06:45",
        motivo="Checó fuera de su puesto",
    )
    assert "6:45 a.m., hora de Noroeste" in html
    _corregir(
        cliente,
        ana,
        paso="guardar",
        checada=str(entrada.pk),
        accion="AJUSTAR_HORA",
        hora="06:45",
        motivo="Checó fuera de su puesto",
    )
    k = Correccion.objects.get()
    assert k.instante_corregido == datetime(2026, 11, 23, 6, 45, tzinfo=ZoneInfo("America/Tijuana"))


def test_anular_hoy_avisa_que_no_se_puede_volver_a_marcar(
    cliente: Client, ana: Empleado, dispositivo: Dispositivo
) -> None:
    hoy = date(2026, 11, 25)
    entrada = _checar(ana, dispositivo, "ENTRADA", hoy, 7)
    html = _corregir(
        cliente, ana, hoy, paso="revisar", checada=str(entrada.pk), accion="ANULAR", motivo="Error"
    )
    assert "el celular no dejará volver a marcar esa checada hoy" in html
