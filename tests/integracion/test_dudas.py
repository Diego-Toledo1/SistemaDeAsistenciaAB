"""Botón "Tengo una duda" del celular (parte 6b; D-063, D-073, D-101)."""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from unittest.mock import ANY, patch
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone

from asistencia.catalogos.models import Puesto
from asistencia.celular.acceso import COOKIE_CELULAR
from asistencia.configuracion.models import ConfiguracionReglas, SinConfiguracion
from asistencia.dispositivos import servicios as celulares
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import Empleado
from asistencia.registros.models import AccionCorreccion, Checada, Correccion, MensajeDuda
from tests.integracion.utiles import a_mediodia

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]


@pytest.fixture(autouse=True)
def _a_mediodia() -> Iterator[None]:
    """Fuera de la medianoche: el "hoy" del centro y el del puesto coinciden."""
    with a_mediodia():
        yield


IDENTIFICAR = "/celular/api/identificar/"
CHECAR = "/celular/api/checar/"
DUDA = "/celular/api/duda/"
NOMBRE = "persona ficticia uno"
CANCUN = ZoneInfo("America/Cancun")


@pytest.fixture
def activado(puesto: Puesto, admin: User) -> celulares.CelularActivado:
    return celulares.activar(celulares.generar_codigo(puesto, admin).codigo)


def _cliente(activado: celulares.CelularActivado) -> Client:
    c = Client()
    c.cookies[COOKIE_CELULAR] = activado.token
    return c


@pytest.fixture
def cliente(activado: celulares.CelularActivado) -> Client:
    return _cliente(activado)


def _post(cliente: Client, ruta: str, datos: Any) -> Any:
    return cliente.post(ruta, json.dumps(datos), content_type="application/json")


def _identificar(cliente: Client, nombre: str = NOMBRE) -> dict[str, Any]:
    r = _post(cliente, IDENTIFICAR, {"nombre": nombre})
    assert r.status_code == 200, r.content
    return dict(r.json())


def _entrar(cliente: Client) -> dict[str, Any]:
    """Registra la entrada y devuelve la identificación siguiente, con su permiso de duda."""
    d = _identificar(cliente)
    r = _post(
        cliente,
        CHECAR,
        {"ficha": d["ficha"], "tipo": "ENTRADA", "id_solicitud": str(uuid.uuid4())},
    )
    assert r.status_code == 200, r.content
    return _identificar(cliente)


def _duda(cliente: Client, ficha: str, texto: str = "No llegó mi relevo", **extra: Any) -> Any:
    return _post(
        cliente,
        DUDA,
        {"ficha": ficha, "texto": texto, "id_solicitud": str(uuid.uuid4()), **extra},
    )


def _checadas_del_dia(empleado: Empleado, activado: Any, *tipos: str) -> None:
    hoy = fecha_local(timezone.now(), CANCUN)
    for tipo in tipos:
        Checada.objects.create(
            empleado=empleado,
            dispositivo=activado.dispositivo,
            puesto=empleado.puesto,
            zona_horaria="America/Cancun",
            fuera_de_puesto=False,
            tipo=tipo,
            fecha_local=hoy,
            id_solicitud=uuid.uuid4(),
        )


def _reglas(dudas: int) -> None:
    ConfiguracionReglas.objects.create(
        vigente_desde=date(2026, 1, 2),
        tolerancia_entrada_min=15,
        dias_laborales=[0, 1, 2, 3, 4, 5],
        regla_comida="B",
        duracion_comida_min=60,
        tolerancia_comida_min=0,
        minutos_entre_checadas=5,
        dudas_por_dia=dudas,
        motivo="Prueba de dudas por día",
    )


# --- Cuándo se permite ---------------------------------------------------------


def test_sin_entrada_no_hay_duda(cliente: Client, empleado: Empleado) -> None:
    d = _identificar(cliente)
    assert d["siguiente"] == "ENTRADA" and d["duda"] is None


def test_envia_una_duda(cliente: Client, empleado: Empleado, activado: Any) -> None:
    d = _entrar(cliente)
    assert d["duda"]["limite"] == 3 and d["duda"]["restantes"] == 3
    r = _duda(cliente, d["duda"]["ficha"], "  No llegó\n\tmi   relevo  ")
    assert r.status_code == 200 and r.json()["enviada"] is True
    m = MensajeDuda.objects.get()
    assert m.texto == "No llegó mi relevo"  # espacios y saltos se juntan
    assert (m.empleado_id, m.dispositivo_id, m.puesto_id) == (
        empleado.pk,
        activado.dispositivo.pk,
        empleado.puesto_id,
    )
    assert m.zona_horaria == "America/Cancun"
    assert m.fecha_local == fecha_local(m.enviado_en, CANCUN)
    assert _identificar(cliente)["duda"]["restantes"] == 2
    # No cambia ningún registro (D-073).
    assert Checada.objects.count() == 1 and not Correccion.objects.exists()


@pytest.mark.parametrize("hechas", [["SALIDA_COMIDA"], ["SALIDA_COMIDA", "REGRESO_COMIDA"]])
def test_en_comida_o_de_regreso_si_hay_duda(
    cliente: Client, empleado: Empleado, activado: Any, hechas: list[str]
) -> None:
    _checadas_del_dia(empleado, activado, "ENTRADA", *hechas)
    d = _identificar(cliente)
    assert d["duda"] is not None
    assert _duda(cliente, d["duda"]["ficha"]).status_code == 200


def test_despues_de_la_salida_no_hay_duda(
    cliente: Client, empleado: Empleado, activado: Any
) -> None:
    """D-101: después de la salida el trabajador ya no está."""
    d = _entrar(cliente)
    ficha = d["duda"]["ficha"]
    _checadas_del_dia(empleado, activado, "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA")
    assert _identificar(cliente)["duda"] is None
    # La ficha de antes de la salida ya no sirve.
    r = _duda(cliente, ficha)
    assert (r.status_code, r.json()["error"]) == (422, "duda_no_permitida")
    assert not MensajeDuda.objects.exists()


def test_entrada_por_registro_manual_cuenta(
    cliente: Client, empleado: Empleado, admin: User
) -> None:
    """Como en el celular (D-098): la entrada que registró el administrador vale."""
    ahora = timezone.now()
    Correccion.objects.create(
        accion=AccionCorreccion.AGREGAR,
        empleado=empleado,
        tipo="ENTRADA",
        instante_corregido=ahora - timedelta(hours=1),
        puesto=empleado.puesto,
        zona_horaria="America/Cancun",
        fuera_de_puesto=False,
        ubicacion_texto="Caseta ficticia",
        motivo="Registro manual de prueba",
        autor=admin,
    )
    d = _identificar(cliente)
    assert d["duda"] is not None
    assert _duda(cliente, d["duda"]["ficha"]).status_code == 200


def test_jornada_inconsistente_no_da_duda(
    cliente: Client, empleado: Empleado, activado: Any
) -> None:
    _checadas_del_dia(empleado, activado, "SALIDA")  # salida sin entrada
    r = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE})
    assert r.json()["error"] == "jornada_inconsistente"


# --- Límite por día (configurable) ---------------------------------------------


def test_limite_de_tres_por_dia(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    for n in range(3):
        assert _duda(cliente, ficha, f"Duda número {n}").status_code == 200
    r = _duda(cliente, ficha, "Una más")
    assert (r.status_code, r.json()["error"], r.json()["limite"]) == (422, "limite_dudas", 3)
    assert MensajeDuda.objects.count() == 3
    d = _identificar(cliente)["duda"]
    assert (d["limite"], d["restantes"]) == (3, 0)


def test_el_limite_es_por_persona(cliente: Client, empleado: Empleado, activado: Any) -> None:
    otra = Empleado.objects.create(
        nombre_completo="Persona Ficticia Dos",
        tipo="GUARDIA",
        empresa=empleado.empresa,
        puesto=empleado.puesto,
        fecha_alta=empleado.fecha_alta,
    )
    ficha = _entrar(cliente)["duda"]["ficha"]
    for _ in range(3):
        assert _duda(cliente, ficha).status_code == 200
    _checadas_del_dia(otra, activado, "ENTRADA")
    d = _identificar(cliente, "persona ficticia dos")["duda"]
    assert d["restantes"] == 3
    assert _duda(cliente, d["ficha"]).status_code == 200


def test_limite_configurable(cliente: Client, empleado: Empleado) -> None:
    _reglas(1)
    ficha = _entrar(cliente)["duda"]["ficha"]
    assert _duda(cliente, ficha).status_code == 200
    assert _duda(cliente, ficha).json() == {"error": "limite_dudas", "limite": 1, "ahora": ANY}


def test_con_cero_no_hay_boton(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    _reglas(0)
    assert _identificar(cliente)["duda"] is None
    assert _duda(cliente, ficha).json()["error"] == "duda_no_permitida"


def test_sin_reglas_no_se_reciben(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    with patch("asistencia.registros.servicios.reglas_vigentes", side_effect=SinConfiguracion):
        r = _duda(cliente, ficha)
    assert r.json()["error"] == "duda_no_permitida"
    assert not MensajeDuda.objects.exists()


# --- Doble envío y solicitudes raras --------------------------------------------


def test_doble_envio_guarda_una(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    cuerpo = {"ficha": ficha, "texto": "Se me olvidó el gafete", "id_solicitud": str(uuid.uuid4())}
    for _ in range(3):
        r = _post(cliente, DUDA, cuerpo)
        assert r.status_code == 200 and r.json()["enviada"] is True
    assert MensajeDuda.objects.count() == 1
    # Repetir no gasta del límite.
    assert _identificar(cliente)["duda"]["restantes"] == 2


def test_misma_solicitud_con_otro_texto_se_rechaza(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    solicitud = str(uuid.uuid4())
    base = {"ficha": ficha, "id_solicitud": solicitud}
    assert _post(cliente, DUDA, {**base, "texto": "Primera duda"}).status_code == 200
    r = _post(cliente, DUDA, {**base, "texto": "Otra cosa distinta"})
    assert (r.status_code, r.json()["error"]) == (422, "solicitud_invalida")
    assert MensajeDuda.objects.get().texto == "Primera duda"


def test_reintento_tardio_de_algo_guardado_lo_confirma(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    cuerpo = {"ficha": ficha, "texto": "Duda con señal mala", "id_solicitud": str(uuid.uuid4())}
    assert _post(cliente, DUDA, cuerpo).status_code == 200
    tarde = timezone.now() + timedelta(hours=1)
    with patch("django.core.signing.time.time", return_value=tarde.timestamp()):
        r = _post(cliente, DUDA, cuerpo)
    assert r.status_code == 200 and MensajeDuda.objects.count() == 1


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "   ",
        "\n\t",
        "123 456 7890",  # números en lugar de letras
        "!!! ??? ...",
        "ab",
        "a b c d e",
        "​​​​",  # invisibles
        "​a​b​",
        "12:30 3:00",
        "①②③ ²³¹ ⅠⅡⅢ",  # números que no son dígitos (revisión de la 6b)
        "palabra " * 40,  # más de 300 al limpiarse
    ],
)
def test_texto_que_no_dice_nada_se_rechaza(cliente: Client, empleado: Empleado, texto: str) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    r = _duda(cliente, ficha, texto)
    assert (r.status_code, r.json()["error"]) == (422, "duda_invalida")
    assert not MensajeDuda.objects.exists()


@pytest.mark.parametrize(
    ("texto", "guardado"),
    [
        ("mi gafete 123", "mi gafete 123"),
        ("no\nllegó\r\nmi\trelevo", "no llegó mi relevo"),  # saltos separan palabras
        ("ho\x00la jefe", "hola jefe"),  # PostgreSQL no guarda el carácter nulo
        ("hola \ud800jefe", "hola jefe"),  # mitad de un par sustituto
        ("ayuda​ por favor", "ayuda por favor"),
        ("<script>alert(1)</script> ayuda", "<script>alert(1)</script> ayuda"),
        ("Ñoño ÁÉÍÓÚ", "Ñoño ÁÉÍÓÚ"),
        ("x" * 3 + " " + "y" * 296, "x" * 3 + " " + "y" * 296),  # 300 justos
    ],
)
def test_texto_valido_se_guarda_limpio(
    cliente: Client, empleado: Empleado, texto: str, guardado: str
) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    assert _duda(cliente, ficha, texto).status_code == 200
    assert MensajeDuda.objects.get().texto == guardado


@pytest.mark.parametrize(
    "cambio",
    [
        {"texto": None},
        {"texto": 5},
        {"texto": ["hola"]},
        {"texto": "a" * 2001},
        {"ficha": None},
        {"id_solicitud": "no-es-uuid"},
        {"id_solicitud": 5},
    ],
)
def test_peticion_mal_formada(cliente: Client, empleado: Empleado, cambio: dict[str, Any]) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    cuerpo = {"ficha": ficha, "texto": "Una duda", "id_solicitud": str(uuid.uuid4()), **cambio}
    r = _post(cliente, DUDA, cuerpo)
    assert (r.status_code, r.json()["error"]) == (400, "peticion_invalida")
    assert not MensajeDuda.objects.exists()


def test_si_la_base_rechaza_el_texto_es_falla_del_sistema(
    cliente: Client, empleado: Empleado, caplog: pytest.LogCaptureFixture
) -> None:
    """Una regla de la base desalineada con la del código no se disfraza de doble envío."""
    ficha = _entrar(cliente)["duda"]["ficha"]
    with patch("asistencia.registros.dudas.revisar_texto", return_value="ab"):
        r = _duda(cliente, ficha)
    assert (r.status_code, r.json()["error"]) == (500, "fallo")
    assert "duda_texto_obligatorio" in caplog.text
    assert not MensajeDuda.objects.exists()


def test_solo_post(cliente: Client) -> None:
    assert cliente.get(DUDA).status_code == 405


# --- La ficha -------------------------------------------------------------------


def test_la_ficha_de_checar_no_sirve_para_la_duda(cliente: Client, empleado: Empleado) -> None:
    d = _entrar(cliente)
    r = _duda(cliente, d["ficha"])
    assert r.json()["error"] == "ficha_invalida"


def test_la_ficha_de_duda_no_sirve_para_checar(cliente: Client, empleado: Empleado) -> None:
    d = _entrar(cliente)
    r = _post(
        cliente,
        CHECAR,
        {"ficha": d["duda"]["ficha"], "tipo": "SALIDA_COMIDA", "id_solicitud": str(uuid.uuid4())},
    )
    assert r.json()["error"] == "ficha_invalida"


def test_ficha_de_otro_celular(
    cliente: Client, empleado: Empleado, puesto: Puesto, admin: User
) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    otro = _cliente(celulares.activar(celulares.generar_codigo(puesto, admin).codigo))
    assert _duda(otro, ficha).json()["error"] == "ficha_invalida"


def test_ficha_alterada(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    assert _duda(cliente, ficha[:-2] + "xx").json()["error"] == "ficha_invalida"
    assert _duda(cliente, "ñ" + ficha).json()["error"] == "ficha_invalida"


@pytest.mark.parametrize(("segundos", "sirve"), [(600 + 120 - 2, True), (600 + 120 + 2, False)])
def test_diez_minutos_para_escribir(
    cliente: Client, empleado: Empleado, segundos: int, sirve: bool
) -> None:
    """D-101: 10 minutos, más el tiempo de la pantalla del nombre."""
    ficha = _entrar(cliente)["duda"]["ficha"]
    luego = timezone.now() + timedelta(seconds=segundos)
    with (
        patch("django.core.signing.time.time", return_value=luego.timestamp()),
        patch("django.utils.timezone.now", return_value=luego),
    ):
        r = _duda(cliente, ficha)
    if sirve:
        assert r.status_code == 200, r.content
    else:
        assert r.json()["error"] == "ficha_invalida"


def test_al_pasar_la_medianoche_no_se_envia(
    cliente: Client, empleado: Empleado, activado: Any
) -> None:
    antes = datetime(2026, 11, 30, 4, 55, tzinfo=UTC)  # 23:55 del 29 en Cancún
    despues = antes + timedelta(minutes=8)  # 00:03 del 30
    with patch("django.utils.timezone.now", return_value=antes):
        ficha = _entrar(cliente)["duda"]["ficha"]
    # Aunque siguiera en jornada (turno que cruza la medianoche), la ficha es del día 29.
    with (
        patch("django.utils.timezone.now", return_value=despues),
        patch("django.core.signing.time.time", return_value=despues.timestamp()),
        patch("asistencia.registros.servicios.en_jornada", return_value=True) as jornada,
    ):
        r = _duda(cliente, ficha)
    assert r.json()["error"] == "duda_no_permitida"
    jornada.assert_not_called()  # lo detuvo el cambio de día, no la jornada
    assert not MensajeDuda.objects.exists()


def test_empleado_dado_de_baja(cliente: Client, empleado: Empleado) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    Empleado.objects.filter(pk=empleado.pk).update(fecha_baja=date(2026, 1, 1))
    assert _duda(cliente, ficha).json()["error"] == "empleado_no_activo"


def test_celular_revocado(cliente: Client, empleado: Empleado, activado: Any, admin: User) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    celulares.revocar(activado.dispositivo.pk, "Celular perdido", admin)
    r = _duda(cliente, ficha)
    assert (r.status_code, r.json()["error"]) == (401, "no_autorizado")
    assert not MensajeDuda.objects.exists()


def test_celular_suspendido(
    cliente: Client, empleado: Empleado, activado: Any, admin: User
) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    celulares.suspender(activado.dispositivo.pk, "Se queda en la oficina", admin)
    r = _duda(cliente, ficha)
    assert (r.status_code, r.json()["error"]) == (423, "suspendido")
    assert not MensajeDuda.objects.exists()


def test_reintento_de_duda_tras_suspender_la_confirma(
    cliente: Client, empleado: Empleado, activado: Any, admin: User
) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    solicitud = str(uuid.uuid4())
    assert _duda(cliente, ficha, id_solicitud=solicitud).status_code == 200
    celulares.suspender(activado.dispositivo.pk, "Se queda en la oficina", admin)
    r = _duda(cliente, ficha, id_solicitud=solicitud)
    assert r.status_code == 200 and r.json()["enviada"] is True
    assert MensajeDuda.objects.count() == 1
    # Identificarse ya no se puede: 423 desde el acceso del celular.
    r = _post(cliente, IDENTIFICAR, {"nombre": NOMBRE})
    assert (r.status_code, r.json()) == (423, {"error": "suspendido"})


def test_puesto_inactivo(cliente: Client, empleado: Empleado, puesto: Puesto) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    Puesto.objects.filter(pk=puesto.pk).update(activo=False)
    r = _duda(cliente, ficha)
    assert (r.status_code, r.json()["error"]) == (401, "no_autorizado")
    assert not MensajeDuda.objects.exists()


# --- Privacidad -------------------------------------------------------------------


def test_el_texto_no_va_a_los_logs(
    cliente: Client, empleado: Empleado, caplog: pytest.LogCaptureFixture
) -> None:
    ficha = _entrar(cliente)["duda"]["ficha"]
    secreto = "Mi vecino me amenazó anoche"
    caplog.set_level(logging.DEBUG)
    for _ in range(4):  # la cuarta choca con el límite
        _duda(cliente, ficha, secreto)
    _duda(cliente, ficha[:-1], secreto)
    with (
        patch("asistencia.registros.dudas._enviar", side_effect=RuntimeError("falla")),
        pytest.raises(RuntimeError),
    ):
        _duda(cliente, ficha, secreto)
    assert secreto not in caplog.text
    assert "amenaz" not in caplog.text
