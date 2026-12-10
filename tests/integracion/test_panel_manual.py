"""Panel, parte 5b: registro manual y corrección de registros manuales."""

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
from asistencia.personal.models import AsignacionHorario, Empleado, Horario
from asistencia.personal.servicios import registrar_vacaciones
from asistencia.registros.calculo import evaluar_periodo
from asistencia.registros.correcciones import (
    CAMBIO_EN_EL_DIA,
    HORA_INEXISTENTE,
    checadas_del_dia,
    version_del_dia,
)
from asistencia.registros.manual import FUERA_DEL_PERIODO, PUESTO_INACTIVO
from asistencia.registros.models import Checada, Correccion
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
TIJUANA = ZoneInfo("America/Tijuana")
LUNES = date(2026, 11, 23)
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún.
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)
RUTA = "/panel/manual/"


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
    return User.objects.create_user(username="admin_manual", is_staff=True)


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
        telefono="0001234567",
    )
    horario = Horario.objects.create(
        nombre=f"Siete {uuid.uuid4().hex[:8]}", hora_entrada=time(7), duracion_min=480
    )
    AsignacionHorario.objects.create(empleado=e, horario=horario, vigente_desde=date(2026, 1, 1))
    return e


@pytest.fixture
def ana(puesto: Puesto, empresa: Empresa) -> Empleado:
    return _empleado(puesto, empresa, "Ana Manual Ficticia")


@pytest.fixture
def tijuana(puesto: Puesto) -> Puesto:
    return Puesto.objects.create(
        servicio=puesto.servicio, nombre="Puesto Tijuana", zona_horaria="America/Tijuana"
    )


def _etiqueta(e: Empleado) -> str:
    return acciones.etiqueta(Empleado.objects.select_related("puesto__servicio").get(pk=e.pk))


def _datos(e: Empleado, **cambios: str) -> dict[str, str]:
    datos = {
        "empleado": _etiqueta(e),
        "fecha": "2026-11-23",
        "tipo": "ENTRADA",
        "hora": "07:05",
        "puesto": str(e.puesto_id),
        "ubicacion": "Caseta de la entrada principal",
        "motivo": "El celular no tenía batería",
    }
    datos.update(cambios)
    return datos


def _version(e: Empleado, fecha: date = LUNES) -> str:
    return version_del_dia(checadas_del_dia(e, fecha))


def _enviar(cliente: Client, paso: str, datos: dict[str, str], **extra: str) -> str:
    r = cliente.post(RUTA, {"paso": paso, **datos, **extra})
    assert r.status_code in (200, 302)
    return r.content.decode()


def _guardar(cliente: Client, e: Empleado, datos: dict[str, str]) -> str:
    return _enviar(
        cliente, "guardar", datos, version=_version(e, date.fromisoformat(datos["fecha"]))
    )


# Acceso


def test_exige_administrador(jefe: User, ana: Empleado) -> None:
    assert Client().get(RUTA).status_code == 404
    assert Client().post(RUTA, {"paso": "guardar", **_datos(ana)}).status_code == 404
    parcial = Client()
    parcial.force_login(jefe)
    assert parcial.get(RUTA).status_code == 302
    assert not Correccion.objects.exists()


def test_exige_csrf(jefe: User, ana: Empleado) -> None:
    estricto = cliente_verificado(jefe)
    estricto.handler.enforce_csrf_checks = True
    r = estricto.post(RUTA, {"paso": "guardar", "version": _version(ana), **_datos(ana)})
    assert r.status_code == 403
    assert not Correccion.objects.exists()


def test_menu_y_botones(cliente: Client, ana: Empleado) -> None:
    assert f'href="{RUTA}"' in cliente.get("/panel/").content.decode()
    ficha = cliente.get(f"/panel/empleados/{ana.pk}/", {"mes": "2026-11"}).content.decode()
    assert f"{RUTA}?empleado={ana.pk}" in ficha
    assert f"{RUTA}?empleado={ana.pk}&amp;fecha=2026-11-23" in ficha


def test_formulario_con_la_persona_elegida(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(RUTA, {"empleado": str(ana.pk), "fecha": "2026-11-23"}).content.decode()
    assert f'value="{_etiqueta(ana)}"' in html and 'value="2026-11-23"' in html
    assert "Ana Manual Ficticia" in html  # en la lista de personas
    assert "Puesto 1, Servicio ficticio, Ciudad ficticia (Zona ficticia)" in html


@pytest.mark.parametrize("empleado", ["abc", "99999999999", "-1", "1 OR 1=1"])
def test_parametros_raros(cliente: Client, ana: Empleado, empleado: str) -> None:
    r = cliente.get(RUTA, {"empleado": empleado, "fecha": "<script>"})
    assert r.status_code == 200 and "<script>" not in r.content.decode()


# Guardar


def test_revisar_muestra_los_datos_y_no_guarda(cliente: Client, ana: Empleado) -> None:
    html = _enviar(cliente, "revisar", _datos(ana))
    assert "¿Guardar este registro?" in html
    assert "Entrada, lunes 23 de noviembre, 7:05 a.m., hora de Sureste" in html
    assert "000 123 4567" in html and "Empresa ficticia" in html  # datos de la persona
    assert f'name="version" value="{_version(ana)}"' in html
    assert not Correccion.objects.exists()


def test_guardar(cliente: Client, ana: Empleado, jefe: User) -> None:
    r = cliente.post(
        RUTA, {"paso": "guardar", "version": _version(ana), **_datos(ana)}, follow=True
    )
    k = Correccion.objects.get()
    assert (k.accion, k.tipo, k.empleado_id, k.autor) == ("AGREGAR", "ENTRADA", ana.pk, jefe)
    assert k.instante_corregido == datetime(2026, 11, 23, 7, 5, tzinfo=CANCUN)
    assert (k.puesto_id, k.zona_horaria, k.fuera_de_puesto) == (
        ana.puesto_id,
        "America/Cancun",
        False,
    )
    assert k.ubicacion_texto == "Caseta de la entrada principal"
    assert not Checada.objects.exists()  # nunca se crea una checada del celular
    bit = Bitacora.objects.get(accion="REGISTRO_MANUAL")
    assert bit.actor == jefe and set(bit.detalle) == {"empleado"}
    html = r.content.decode()
    assert "Registro manual guardado" in html
    lunes = html.split("Lunes 23 de noviembre</td>", 1)[1].split("</tr>", 1)[0]
    assert "7:05 a.m." in lunes and "Corregida" in lunes
    dia = evaluar_periodo([ana], LUNES, LUNES, AHORA)[ana.pk][0]
    assert dia.resultado is not None and dia.resultado.asistio


def test_en_otro_puesto_y_otra_zona(cliente: Client, ana: Empleado, tijuana: Puesto) -> None:
    datos = _datos(ana, puesto=str(tijuana.pk), hora="06:30")
    html = _enviar(cliente, "revisar", datos)
    assert "hora de Noroeste" in html and "queda como fuera de su puesto" in html
    _guardar(cliente, ana, datos)
    k = Correccion.objects.get()
    assert (k.zona_horaria, k.fuera_de_puesto) == ("America/Tijuana", True)
    assert k.instante_corregido == datetime(2026, 11, 23, 6, 30, tzinfo=TIJUANA)
    dia = evaluar_periodo([ana], LUNES, LUNES, AHORA)[ana.pk][0]
    assert dia.resultado is not None
    assert "FUERA_DE_PUESTO" in {str(i) for i in dia.resultado.incidencias}


def test_en_vacaciones_avisa(cliente: Client, ana: Empleado, jefe: User) -> None:
    registrar_vacaciones(ana.pk, LUNES, LUNES, jefe)
    assert "Ese día está de vacaciones" in _enviar(cliente, "revisar", _datos(ana))


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"tipo": "SALIDA", "hora": "15:00"}, "Antes falta registrar: entrada, salida a comer"),
        ({"fecha": "2026-11-25", "hora": "18:00"}, "Esa hora todavía no llega"),
        ({"fecha": "2025-12-31"}, FUERA_DEL_PERIODO),
        ({"empleado": "Nadie Ficticio"}, "elige a la persona de la lista"),
        ({"puesto": "999999"}, "elige un puesto de la lista"),
        ({"tipo": "DESAYUNO"}, "elige el tipo"),
        ({"hora": "25:00"}, "la hora no es válida"),
        ({"ubicacion": "  "}, "escribe la ubicación"),
        ({"ubicacion": "a b"}, "Escribe la ubicación con al menos una palabra."),
        ({"motivo": "o k"}, "Explica el motivo con al menos una palabra."),
        ({"fecha": "2026-03-08", "hora": "02:30", "puesto": "TIJUANA"}, HORA_INEXISTENTE),
    ],
)
def test_rechazos(
    cliente: Client, ana: Empleado, tijuana: Puesto, cambios: dict[str, str], mensaje: str
) -> None:
    if cambios.get("puesto") == "TIJUANA":
        cambios = {**cambios, "puesto": str(tijuana.pk)}
    datos = _datos(ana, **cambios)
    for paso in ("revisar", "guardar"):
        html = _enviar(cliente, paso, datos, version=_version(ana, LUNES))
        assert mensaje in html, paso
    assert not Correccion.objects.exists()


def test_puesto_inactivo(cliente: Client, ana: Empleado, tijuana: Puesto) -> None:
    Puesto.objects.filter(pk=tijuana.pk).update(activo=False)
    # Ya no aparece en la lista; aunque se mande, no se acepta.
    html = _enviar(cliente, "revisar", _datos(ana, puesto=str(tijuana.pk)))
    assert "elige un puesto de la lista" in html
    from asistencia.registros.correcciones import CorreccionInvalida
    from asistencia.registros.manual import revisar_registro

    with pytest.raises(CorreccionInvalida, match=PUESTO_INACTIVO):
        revisar_registro(ana.pk, tijuana.pk, LUNES, "ENTRADA", time(7), "Caseta", AHORA)  # type: ignore[arg-type]


def test_ya_existe_esa_checada(cliente: Client, ana: Empleado, dispositivo: Dispositivo) -> None:
    Checada.objects.create(
        empleado=ana,
        dispositivo=dispositivo,
        puesto=ana.puesto,
        fuera_de_puesto=False,
        zona_horaria="America/Cancun",
        tipo="ENTRADA",
        registrada_en=datetime.combine(LUNES, time(7), tzinfo=CANCUN),
        fecha_local=LUNES,
        id_solicitud=uuid.uuid4(),
    )
    assert "Ya existe esa checada ese día" in _enviar(cliente, "revisar", _datos(ana))


def test_homonimos_se_eligen_por_numero(
    cliente: Client, ana: Empleado, puesto: Puesto, empresa: Empresa
) -> None:
    otra = _empleado(puesto, empresa, "Ana Manual Ficticia")
    # Solo el nombre no basta: hay dos.
    assert "elige a la persona de la lista" in _enviar(
        cliente, "revisar", _datos(ana, empleado="Ana Manual Ficticia")
    )
    # Con su número, es la otra; un número que no corresponde al nombre no se acepta.
    _guardar(cliente, otra, _datos(otra))
    assert Correccion.objects.get().empleado_id == otra.pk
    # Un número que no corresponde al nombre escrito no se acepta.
    beto = _empleado(puesto, empresa, "Beto Manual Ficticio")
    falsa = _etiqueta(ana).replace(f"núm. {ana.pk}", f"núm. {beto.pk}")
    html = _enviar(cliente, "revisar", _datos(ana, empleado=falsa))
    assert "elige a la persona de la lista" in html


def test_nombre_unico_sin_numero(cliente: Client, ana: Empleado) -> None:
    html = _enviar(cliente, "revisar", _datos(ana, empleado="ana manual ficticia"))
    assert "¿Guardar este registro?" in html


def test_doble_envio_guarda_uno(cliente: Client, ana: Empleado) -> None:
    datos = _datos(ana)
    version = _version(ana)
    _enviar(cliente, "guardar", datos, version=version)
    # El segundo envío no guarda otro: avisa que ya estaba (ver la prueba siguiente).
    r = cliente.post(RUTA, {"paso": "guardar", **datos, "version": version})
    assert r.status_code == 302 and Correccion.objects.count() == 1


def test_cambiar_algo_conserva_lo_escrito(cliente: Client, ana: Empleado) -> None:
    html = _enviar(cliente, "editar", _datos(ana))
    assert "Revisar registro" in html and "El celular no tenía batería" in html
    assert 'class="error"' not in html and not Correccion.objects.exists()


def test_se_escapa(cliente: Client, ana: Empleado) -> None:
    html = _enviar(
        cliente, "revisar", _datos(ana, ubicacion="<script>x</script> caseta", motivo="<b>uno</b>")
    )
    assert "<script>x" not in html and "<b>uno" not in html


# Corregir un registro manual (D-088)


def test_corregir_un_registro_manual(cliente: Client, ana: Empleado, jefe: User) -> None:
    _guardar(cliente, ana, _datos(ana))
    manual = Correccion.objects.get()
    ficha = cliente.get(f"/panel/empleados/{ana.pk}/", {"mes": "2026-11"}).content.decode()
    assert f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23" in ficha
    ruta = f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23"
    html = cliente.get(ruta).content.decode()
    assert "Entrada (registro manual): 7:05 a.m." in html
    datos = {
        "checada": str(manual.pk),
        "accion": "AJUSTAR_HORA",
        "hora": "07:00",
        "motivo": "Hora mal escrita",
    }
    cliente.post(ruta, {"paso": "guardar", "version": _version(ana), **datos})
    ajuste = Correccion.objects.get(accion="AJUSTAR_HORA")
    assert (ajuste.correccion_corregida_id, ajuste.checada_id) == (manual.pk, None)
    assert ajuste.instante_corregido == datetime(2026, 11, 23, 7, tzinfo=CANCUN)
    bit = Bitacora.objects.get(accion="CHECADA_AJUSTADA")
    assert bit.detalle == {"empleado": ana.pk, "registro_manual": str(manual.pk)}
    dia = evaluar_periodo([ana], LUNES, LUNES, AHORA)[ana.pk][0]
    assert dia.resultado is not None
    assert dia.resultado.checadas[0].instante == datetime(2026, 11, 23, 7, tzinfo=CANCUN)
    # Anular el registro manual: el día queda sin entrada.
    cliente.post(
        ruta,
        {"paso": "guardar", "version": _version(ana), **datos, "accion": "ANULAR"},
    )
    assert Correccion.objects.filter(accion="ANULAR", correccion_corregida=manual).exists()
    dia = evaluar_periodo([ana], LUNES, LUNES, AHORA)[ana.pk][0]
    assert dia.resultado is not None and not dia.resultado.checadas
    # El registro manual se conserva.
    assert Correccion.objects.filter(pk=manual.pk, accion="AGREGAR").exists()


# Anomalías (pedidas por el usuario): doble registro, registro diferente, números
# en lugar de letras, espacios, textos largos, formatos raros y datos manipulados.


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        # Números en lugar de letras.
        ({"empleado": "502"}, "elige a la persona de la lista"),
        ({"empleado": "12345678901234567890"}, "elige a la persona de la lista"),
        ({"motivo": "123"}, "Explica el motivo con al menos una palabra."),
        ({"motivo": "12345 678 90"}, "Explica el motivo con al menos una palabra."),
        ({"ubicacion": "123 456"}, "Escribe la ubicación con al menos una palabra."),
        ({"tipo": "1"}, "elige el tipo"),
        ({"hora": "0705"}, "la hora no es válida"),
        ({"fecha": "20261123"}, "la fecha no es válida"),
        ({"puesto": "uno"}, "elige un puesto de la lista"),
        # Formatos diferentes.
        ({"fecha": "23/11/2026"}, "la fecha no es válida"),
        ({"fecha": "2026-02-30"}, "la fecha no es válida"),
        ({"hora": "7:05 pm"}, "la hora no es válida"),
        ({"hora": "07:05:30"}, "la hora no es válida"),
        ({"tipo": "entrada"}, "elige el tipo"),
        ({"tipo": "Entrada"}, "elige el tipo"),
        ({"puesto": "-1"}, "elige un puesto de la lista"),
        # Vacíos, espacios, signos e invisibles.
        ({"empleado": ""}, "elige a la persona de la lista"),
        ({"empleado": "     "}, "elige a la persona de la lista"),
        ({"motivo": "   "}, "explica el motivo"),
        ({"motivo": "..."}, "Explica el motivo con al menos una palabra."),
        ({"motivo": "​​​"}, "Explica el motivo con al menos una palabra."),
        ({"ubicacion": "---"}, "Escribe la ubicación con al menos una palabra."),
        # Textos demasiado largos.
        ({"motivo": "palabra " * 50}, "el motivo debe tener a lo más 300 caracteres"),
        ({"ubicacion": "caseta " * 50}, "la ubicación debe tener a lo más 300 caracteres"),
        ({"empleado": "x" * 401}, "elige a la persona de la lista"),
        # Inyección: se trata como texto y no encuentra a nadie.
        ({"empleado": "' OR 1=1 --"}, "elige a la persona de la lista"),
    ],
)
def test_anomalias_se_rechazan(
    cliente: Client, ana: Empleado, cambios: dict[str, str], mensaje: str
) -> None:
    datos = _datos(ana, **cambios)
    for paso in ("revisar", "guardar"):
        html = _enviar(cliente, paso, datos, version=_version(ana))
        assert mensaje in html, (paso, cambios)
    assert not Correccion.objects.exists()


@pytest.mark.parametrize(
    "empleado",
    [
        "  ana   MANUAL  ficticia ",  # espacios y mayúsculas
        "Ána Manual Fícticia",  # acentos de más
    ],
)
def test_nombre_escrito_distinto_se_reconoce(cliente: Client, ana: Empleado, empleado: str) -> None:
    html = _enviar(cliente, "revisar", _datos(ana, empleado=empleado))
    assert "¿Guardar este registro?" in html and "Ana Manual Ficticia" in html


def test_etiqueta_con_espacios_de_mas_se_reconoce(cliente: Client, ana: Empleado) -> None:
    etiqueta = "  " + _etiqueta(ana).replace(" ", "  ") + " "
    assert "¿Guardar este registro?" in _enviar(cliente, "revisar", _datos(ana, empleado=etiqueta))


def test_motivo_con_numeros_y_letras_se_acepta(cliente: Client, ana: Empleado) -> None:
    _guardar(cliente, ana, _datos(ana, motivo="Celular 3 sin batería", ubicacion="Caseta 2"))
    k = Correccion.objects.get()
    assert (k.motivo, k.ubicacion_texto) == ("Celular 3 sin batería", "Caseta 2")


def test_doble_envio_avisa_que_ya_estaba(cliente: Client, ana: Empleado) -> None:
    datos = _datos(ana)
    version = _version(ana)
    _enviar(cliente, "guardar", datos, version=version)
    r = cliente.post(RUTA, {"paso": "guardar", **datos, "version": version}, follow=True)
    html = r.content.decode()
    assert "Ese registro manual ya estaba guardado" in html
    assert CAMBIO_EN_EL_DIA not in html and Correccion.objects.count() == 1


def test_triple_envio_guarda_uno(cliente: Client, ana: Empleado) -> None:
    datos = _datos(ana)
    version = _version(ana)
    for _ in range(3):
        cliente.post(RUTA, {"paso": "guardar", **datos, "version": version})
    assert Correccion.objects.count() == 1
    assert Bitacora.objects.filter(accion="REGISTRO_MANUAL").count() == 1


def test_mismo_tipo_con_otra_hora_se_rechaza(cliente: Client, ana: Empleado) -> None:
    _guardar(cliente, ana, _datos(ana))
    html = _guardar(cliente, ana, _datos(ana, hora="07:30"))
    assert "Ya existe esa checada ese día" in html and Correccion.objects.count() == 1


def test_mismo_registro_en_otro_puesto_se_rechaza(
    cliente: Client, ana: Empleado, tijuana: Puesto
) -> None:
    _guardar(cliente, ana, _datos(ana))
    html = _guardar(cliente, ana, _datos(ana, puesto=str(tijuana.pk), hora="05:00"))
    assert "Ya existe esa checada ese día" in html and Correccion.objects.count() == 1


def test_registro_desordenado_se_rechaza(cliente: Client, ana: Empleado) -> None:
    _guardar(cliente, ana, _datos(ana, hora="07:00"))
    html = _guardar(cliente, ana, _datos(ana, tipo="SALIDA_COMIDA", hora="06:00"))
    assert "No respeta el orden" in html and Correccion.objects.count() == 1


def test_version_manipulada_no_guarda(cliente: Client, ana: Empleado) -> None:
    html = _enviar(cliente, "guardar", _datos(ana), version="x" * 32)
    assert CAMBIO_EN_EL_DIA in html and not Correccion.objects.exists()


def test_sin_version_no_guarda(cliente: Client, ana: Empleado) -> None:
    # Sin la huella de la confirmación no se guarda: obliga a pasar por "Revisar".
    _enviar(cliente, "guardar", _datos(ana))
    assert not Correccion.objects.exists()


def test_campos_de_mas_se_ignoran(cliente: Client, ana: Empleado, jefe: User) -> None:
    otro = User.objects.create_user(username="otro_ficticio", is_staff=True)
    _guardar(
        cliente,
        ana,
        {**_datos(ana), "autor": str(otro.pk), "fuera_de_puesto": "on", "zona_horaria": "UTC"},
    )
    k = Correccion.objects.get()
    assert (k.autor, k.fuera_de_puesto, k.zona_horaria) == (jefe, False, "America/Cancun")


def test_empleado_dado_de_baja_fuera_de_su_periodo(cliente: Client, ana: Empleado) -> None:
    Empleado.objects.filter(pk=ana.pk).update(fecha_baja=date(2026, 11, 20))
    assert FUERA_DEL_PERIODO in _enviar(cliente, "revisar", _datos(ana))


# Hallazgos de la revisión independiente de la 5b.


def _celular(ana: Empleado, dispositivo: Dispositivo, tipo: str, hora: int) -> Checada:
    return Checada.objects.create(
        empleado=ana,
        dispositivo=dispositivo,
        puesto=ana.puesto,
        fuera_de_puesto=False,
        zona_horaria="America/Cancun",
        tipo=tipo,
        registrada_en=datetime.combine(LUNES, time(hora), tzinfo=CANCUN),
        fecha_local=LUNES,
        id_solicitud=uuid.uuid4(),
    )


def test_el_celular_cuenta_los_registros_manuales(cliente: Client, ana: Empleado) -> None:
    from asistencia.registros.servicios import _siguiente

    assert _siguiente(ana.pk, LUNES) == "ENTRADA"
    _guardar(cliente, ana, _datos(ana))
    assert _siguiente(ana.pk, LUNES) == "SALIDA_COMIDA"
    # Anulado, el celular vuelve a ofrecer la entrada.
    manual = Correccion.objects.get()
    ruta = f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23"
    datos = {"checada": str(manual.pk), "accion": "ANULAR", "motivo": "Registrado por error"}
    cliente.post(ruta, {"paso": "guardar", "version": _version(ana), **datos})
    assert _siguiente(ana.pk, LUNES) == "ENTRADA"


def test_el_celular_no_cuenta_registros_de_otro_dia(
    cliente: Client, ana: Empleado, tijuana: Puesto
) -> None:
    from asistencia.registros.servicios import _siguiente

    # 23:30 del domingo en Tijuana ya es lunes en UTC, pero es domingo en su zona.
    datos = _datos(ana, fecha="2026-11-22", hora="23:30", puesto=str(tijuana.pk))
    _guardar(cliente, ana, datos)
    assert _siguiente(ana.pk, LUNES) == "ENTRADA"
    assert _siguiente(ana.pk, date(2026, 11, 22)) == "SALIDA_COMIDA"


def test_repetida_se_puede_anular_aunque_haya_posteriores(
    cliente: Client, ana: Empleado, jefe: User, dispositivo: Dispositivo
) -> None:
    # Dos entradas (una del celular y una manual) y una salida a comer.
    _guardar(cliente, ana, _datos(ana))
    _celular(ana, dispositivo, "ENTRADA", 7)
    _celular(ana, dispositivo, "SALIDA_COMIDA", 12)
    del_dia = checadas_del_dia(ana, LUNES)
    repetidas = [c for c in del_dia if c.repetida]
    assert len(repetidas) == 2
    ruta = f"/panel/empleados/{ana.pk}/corregir/?fecha=2026-11-23"
    html = cliente.get(ruta).content.decode()
    assert "Hay dos de este tipo" in html
    manual = next(c for c in repetidas if c.manual)
    # Ajustar una repetida no se permite; anularla sí, sin tocar la comida.
    datos = {
        "checada": str(manual.id),
        "accion": "AJUSTAR_HORA",
        "hora": "07:01",
        "motivo": "Prueba",
    }
    assert (
        "primero anula la que no vale"
        in cliente.post(ruta, {"paso": "revisar", **datos}).content.decode()
    )
    cliente.post(
        ruta,
        {"paso": "guardar", "version": _version(ana), **datos, "accion": "ANULAR"},
    )
    assert Correccion.objects.filter(accion="ANULAR", correccion_corregida_id=manual.id).exists()
    assert not any(c.repetida for c in checadas_del_dia(ana, LUNES))


def test_aviso_al_anular_registro_manual_de_hoy(cliente: Client, ana: Empleado) -> None:
    hoy = "2026-11-25"
    _guardar(cliente, ana, _datos(ana, fecha=hoy, hora="07:00"))
    manual = Correccion.objects.get()
    ruta = f"/panel/empleados/{ana.pk}/corregir/?fecha={hoy}"
    datos = {"checada": str(manual.pk), "accion": "ANULAR", "motivo": "Registrado por error"}
    html = cliente.post(ruta, {"paso": "revisar", **datos}).content.decode()
    assert "el celular volverá a ofrecer esa checada" in html
    assert "no dejará volver a marcar" not in html


def test_boton_por_dia_solo_en_dias_validos(cliente: Client, ana: Empleado) -> None:
    html = cliente.get(f"/panel/empleados/{ana.pk}/", {"mes": "2026-11"}).content.decode()
    assert f"{RUTA}?empleado={ana.pk}&amp;fecha=2026-11-25" in html  # hoy
    assert f"{RUTA}?empleado={ana.pk}&amp;fecha=2026-11-26" not in html  # futuro
    Empleado.objects.filter(pk=ana.pk).update(fecha_baja=date(2026, 11, 20))
    html = cliente.get(f"/panel/empleados/{ana.pk}/", {"mes": "2026-11"}).content.decode()
    assert f"{RUTA}?empleado={ana.pk}&amp;fecha=2026-11-20" in html
    assert f"{RUTA}?empleado={ana.pk}&amp;fecha=2026-11-21" not in html


@pytest.mark.parametrize("valor", ["²", "\u0661", "abc", "-1", "9" * 20])
def test_empleado_raro_en_la_direccion_no_rompe(cliente: Client, valor: str) -> None:
    # "²" pasa isdigit() pero int() lo rechaza: antes daba error 500.
    assert cliente.get(RUTA, {"empleado": valor}).status_code == 200
