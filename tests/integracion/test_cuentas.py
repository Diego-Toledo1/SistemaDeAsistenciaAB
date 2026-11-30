"""Alta de administradores y contraseña temporal (P-016, D-041)."""

from __future__ import annotations

import logging
import re
from datetime import timedelta
from io import StringIO
from typing import Any
from unittest.mock import patch

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import Client
from django.utils import timezone
from django.views.debug import ExceptionReporter
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.auditoria.models import Bitacora
from asistencia.seguridad import cuentas, limites
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.models import ContrasenaTemporal
from tests.integracion.utiles import cliente_verificado, codigo_app

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

INDICE = f"/{settings.ADMIN_RUTA}"
LOGIN = f"{INDICE}login/"
CONTRASENA = f"{INDICE}contrasena/"
VERIFICAR = f"{INDICE}segundo-factor/"
CONFIGURAR = f"{VERIFICAR}configurar/"
PROPIA = "girasol-verde-31"


@pytest.fixture
def temporal(db: None) -> str:
    return cuentas.crear_administrador("jefa_turno")[1]


@pytest.fixture
def usuaria(temporal: str) -> User:
    return User.objects.get(username="jefa_turno")


def _entrar(clave: str, cliente: Client | None = None) -> tuple[Client, bool]:
    cliente = cliente or Client()
    r = cliente.post(LOGIN, {"username": "jefa_turno", "password": clave})
    return cliente, r.status_code == 302


def _poner(cliente: Client, clave: str, otra: str | None = None) -> bool:
    datos = {"new_password1": clave, "new_password2": clave if otra is None else otra}
    r = cliente.post(CONTRASENA, datos)
    return r.status_code == 302 and r["Location"] == VERIFICAR


def test_proceso_completo_del_primer_acceso(temporal: str, usuaria: User) -> None:
    cliente, entro = _entrar(temporal)
    assert entro
    assert cliente.get(LOGIN)["Location"] == VERIFICAR
    assert cliente.get(VERIFICAR)["Location"] == CONTRASENA
    pagina = cliente.get(CONTRASENA)
    assert pagina.status_code == 200 and "no-store" in pagina["Cache-Control"]
    assert _poner(cliente, PROPIA)
    assert cliente.get(INDICE).status_code == 302  # falta el segundo factor
    cliente.get(CONFIGURAR)
    app = TOTPDevice.objects.get()
    assert cliente.post(CONFIGURAR, {"codigo": codigo_app(app)}).status_code == 200
    assert cliente.get(INDICE).status_code == 200
    assert not ContrasenaTemporal.objects.exists()
    assert not _entrar(temporal)[1]
    assert _entrar(PROPIA)[1]


def test_con_la_temporal_no_se_puede_hacer_nada_mas(temporal: str, usuaria: User) -> None:
    cliente, _ = _entrar(temporal)
    for ruta in (VERIFICAR, CONFIGURAR, f"{VERIFICAR}respaldo/"):
        for r in (cliente.get(ruta), cliente.post(ruta, {"codigo": "123456"})):
            assert r["Location"] == CONTRASENA
    assert not TOTPDevice.objects.exists()


def test_temporal_de_un_solo_acceso(temporal: str) -> None:
    assert _entrar(temporal)[1]
    cliente = Client()
    r = cliente.post(LOGIN, {"username": "jefa_turno", "password": temporal})
    assert r.status_code == 200
    assert "venció o ya se usó" in r.content.decode()
    assert "_auth_user_id" not in cliente.session


@pytest.mark.parametrize(("segundos", "sirve"), [(-1, True), (0, False), (1, False)])
def test_vencimiento_en_el_borde(temporal: str, usuaria: User, segundos: int, sirve: bool) -> None:
    fila = ContrasenaTemporal.objects.get()
    assert abs(fila.vence_en - timezone.now() - timedelta(hours=24)) < timedelta(seconds=10)
    momento = fila.vence_en + timedelta(seconds=segundos)
    with patch("asistencia.seguridad.cuentas.timezone.now", return_value=momento):
        if sirve:
            cuentas.canjear_temporal(usuaria, None)
        else:
            with pytest.raises(cuentas.TemporalInvalida):
                cuentas.canjear_temporal(usuaria, None)


def test_temporal_gastada_cuenta_para_el_limite(temporal: str) -> None:
    _entrar(temporal)
    for _ in range(5):
        _entrar(temporal)
    r = Client().post(LOGIN, {"username": "jefa_turno", "password": temporal})
    assert "Demasiados intentos" in r.content.decode()


@pytest.mark.parametrize(
    ("clave", "valida"),
    [
        ("abcdefgh7", False),  # 9
        ("pqmzkwvt73", True),  # 10
        ("1234567890", False),
        ("83920174659283", False),  # solo números, poco común
        ("password123", False),
        ("jefa_turno1", False),
    ],
)
def test_reglas_de_la_contrasena_propia(temporal: str, clave: str, valida: bool) -> None:
    cliente, _ = _entrar(temporal)
    assert _poner(cliente, clave) is valida
    assert ContrasenaTemporal.objects.exists() is not valida


def test_no_se_puede_repetir_la_temporal(usuaria: User) -> None:
    usuaria.set_password("temporal-larga-1")
    usuaria.save()
    ContrasenaTemporal.objects.update(hash_emitido=usuaria.password)
    cliente, _ = _entrar("temporal-larga-1")
    assert not _poner(cliente, "temporal-larga-1")


def test_las_dos_deben_coincidir(temporal: str) -> None:
    cliente, _ = _entrar(temporal)
    assert not _poner(cliente, PROPIA, "otra-distinta-99")


def test_contrasena_propia_exige_sesion_y_csrf(usuaria: User) -> None:
    datos = {"new_password1": PROPIA, "new_password2": PROPIA}
    assert Client().post(CONTRASENA, datos)["Location"] == LOGIN
    estricto = Client(enforce_csrf_checks=True)
    estricto.force_login(usuaria)
    assert estricto.post(CONTRASENA, datos).status_code == 403
    assert ContrasenaTemporal.objects.exists()


def test_sin_temporal_la_pagina_no_cambia_la_contrasena(usuaria: User) -> None:
    """Con sesión a medias no se puede poner contraseña sin saber la actual."""
    ContrasenaTemporal.objects.all().delete()
    antes = usuaria.password
    cliente = Client()
    cliente.force_login(usuaria)
    datos = {"new_password1": PROPIA, "new_password2": PROPIA}
    assert cliente.post(CONTRASENA, datos)["Location"] == VERIFICAR
    usuaria.refresh_from_db()
    assert usuaria.password == antes


def test_temporal_pendiente_quita_el_acceso_aun_verificado(usuaria: User) -> None:
    cliente = cliente_verificado(usuaria)
    assert cliente.get(INDICE).status_code == 302
    ContrasenaTemporal.objects.all().delete()
    assert cliente.get(INDICE).status_code == 200


def test_restablecer_cierra_sesiones_y_conserva_el_segundo_factor(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    abierta = cliente_verificado(usuaria)
    assert abierta.get(INDICE).status_code == 200
    nombre, nueva = cuentas.restablecer("JEFA_turno")
    assert nombre == "jefa_turno"
    assert abierta.get(INDICE).status_code == 302
    cliente, _ = _entrar(nueva)
    assert _poner(cliente, PROPIA)
    assert cliente.get(CONFIGURAR)["Location"] == VERIFICAR  # su app sigue vigente
    assert TOTPDevice.objects.filter(confirmed=True).count() == 1


def test_restablecer_renueva_una_temporal_gastada(temporal: str) -> None:
    sesion_vieja, _ = _entrar(temporal)
    _, nueva = cuentas.restablecer("jefa_turno")
    assert nueva != temporal
    # La sesión abierta con la temporal anterior ya no puede poner contraseña.
    _poner(sesion_vieja, PROPIA)
    assert not _entrar(PROPIA)[1]
    assert _entrar(nueva)[1]


def test_cuenta_nueva_con_minimo_privilegio(usuaria: User) -> None:
    assert usuaria.is_staff and not usuaria.is_superuser
    assert usuaria.get_all_permissions() == {f"{app}.{c}" for app, c in cuentas.PERMISOS}


def test_temporales_distintas_y_con_formato(db: None) -> None:
    claves = {cuentas.crear_administrador(f"persona{i}")[1] for i in range(5)}
    assert len(claves) == 5
    assert all(re.fullmatch(r"[2-9A-HJ-NP-Z]{4}-[2-9A-HJ-NP-Z]{4}", c) for c in claves)


def test_comando_crear() -> None:
    salida = StringIO()
    call_command("crear_administrador", "nueva", stdout=salida)
    hallada = re.search(r"Contraseña temporal: (\S+)", salida.getvalue())
    assert hallada is not None
    assert User.objects.get(username="nueva").check_password(hallada.group(1))
    assert "24 horas" in salida.getvalue()


@pytest.mark.parametrize("nombre", ["jefa_turno", "JEFA_TURNO", "", "con espacio", "x" * 151])
def test_comando_crear_rechaza(usuaria: User, nombre: str) -> None:
    with pytest.raises(CommandError):
        call_command("crear_administrador", nombre)
    assert User.objects.count() == 1


def test_comando_restablecer_rechaza_lo_que_no_es_admin_activo(admin: User, usuaria: User) -> None:
    User.objects.filter(pk=usuaria.pk).update(is_active=False)
    for nombre in ("no_existe", admin.username, "jefa_turno"):
        with pytest.raises(CommandError):
            call_command("restablecer_contrasena", nombre)


def test_bitacora_de_todo_el_ciclo_sin_contrasenas(
    caplog: pytest.LogCaptureFixture, temporal: str, usuaria: User
) -> None:
    caplog.set_level(logging.INFO)
    cliente, _ = _entrar(temporal)
    _poner(cliente, PROPIA)
    _, nueva = cuentas.restablecer("jefa_turno")
    acciones = list(Bitacora.objects.order_by("creada_en").values_list("accion", flat=True))
    assert acciones == [
        "ADMINISTRADOR_CREADO",
        "CONTRASENA_TEMPORAL_USADA",
        "CONTRASENA_CAMBIADA",
        "CONTRASENA_RESTABLECIDA",
    ]
    assert {b.objeto_id for b in Bitacora.objects.all()} == {str(usuaria.pk)}
    volcado = str(list(Bitacora.objects.values())) + caplog.text
    assert all(c not in volcado for c in (temporal, PROPIA, nueva))


def test_cambio_voluntario_se_audita_y_mantiene_la_sesion(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    usuaria.set_password(PROPIA)
    usuaria.save()
    cliente = cliente_verificado(usuaria)
    datos = {
        "old_password": PROPIA,
        "new_password1": "otro-girasol-77",
        "new_password2": "otro-girasol-77",
    }
    ruta = f"{INDICE}password_change/"
    assert cliente.get(ruta).status_code == 200
    assert cliente.post(ruta, {**datos, "old_password": "mala"}).status_code == 200
    cambios = Bitacora.objects.filter(accion="CONTRASENA_CAMBIADA")
    assert not cambios.exists()
    assert cliente.post(ruta, datos)["Location"] == f"{ruta}done/"
    assert cliente.get(INDICE).status_code == 200
    assert cambios.get().actor == usuaria
    assert _entrar("otro-girasol-77")[1]


def _restablecer_en_medio(funcion: str) -> tuple[Any, list[str]]:
    """Restablece la cuenta justo antes de que corra ``cuentas.<funcion>``."""
    real = getattr(cuentas, funcion)
    nuevas: list[str] = []

    def intercalada(*args: Any, **kwargs: Any) -> Any:
        nuevas.append(cuentas.restablecer("jefa_turno")[1])
        return real(*args, **kwargs)

    return patch.object(cuentas, funcion, intercalada), nuevas


def test_restablecer_gana_a_una_contrasena_propia_en_curso(temporal: str) -> None:
    cliente, _ = _entrar(temporal)
    parche, nuevas = _restablecer_en_medio("guardar_contrasena")
    datos = {"new_password1": PROPIA, "new_password2": PROPIA}
    with parche:
        assert cliente.post(CONTRASENA, datos)["Location"] == LOGIN
    assert "_auth_user_id" not in cliente.session
    assert not _entrar(PROPIA)[1]
    assert _entrar(nuevas[0])[1]


def test_restablecer_gana_a_un_cambio_voluntario_en_curso(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    usuaria.set_password(PROPIA)
    usuaria.save()
    cliente = cliente_verificado(usuaria)
    parche, nuevas = _restablecer_en_medio("guardar_contrasena")
    otra = "otro-girasol-77"
    datos = {"old_password": PROPIA, "new_password1": otra, "new_password2": otra}
    with parche:
        assert cliente.post(f"{INDICE}password_change/", datos)["Location"] == LOGIN
    assert cliente.get(INDICE).status_code == 302
    assert not _entrar(otra)[1]
    assert _entrar(nuevas[0])[1]


def test_entrar_con_la_vieja_no_gasta_la_temporal_nueva(temporal: str) -> None:
    parche, nuevas = _restablecer_en_medio("canjear_temporal")
    with parche:
        assert not _entrar(temporal)[1]
    assert _entrar(nuevas[0])[1]


def test_restablecer_no_confunde_cuentas_con_mayusculas(usuaria: User) -> None:
    otra = User.objects.create_user("JEFA_TURNO", password=None, is_staff=True)
    antes = User.objects.get(pk=usuaria.pk).password
    assert cuentas.restablecer("JEFA_TURNO")[0] == otra.username
    assert User.objects.get(pk=usuaria.pk).password == antes
    with pytest.raises(cuentas.CuentaInvalida):
        cuentas.restablecer("Jefa_Turno")  # ambiguo


def test_contrasena_nueva_no_sale_en_el_reporte_de_error(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    usuaria.set_password(PROPIA)
    usuaria.save()
    cliente = cliente_verificado(usuaria)
    otra = "otro-girasol-77"
    datos = {"old_password": PROPIA, "new_password1": otra, "new_password2": otra}
    with patch.object(cuentas, "bloquear_cuenta", side_effect=RuntimeError("fallo")):
        try:
            cliente.post(f"{INDICE}password_change/", datos)
        except RuntimeError as error:
            tb = error.__traceback__
            while (tb is not None and "/django/test/" in tb.tb_frame.f_code.co_filename) or (
                tb is not None and tb.tb_frame.f_code.co_filename == __file__
            ):
                tb = tb.tb_next
            reporte = ExceptionReporter(None, RuntimeError, error, tb).get_traceback_html()
    assert "form_valid" in reporte
    assert otra not in reporte and PROPIA not in reporte


def test_temporal_no_vale_si_la_contrasena_ya_no_es_la_emitida(
    temporal: str, usuaria: User
) -> None:
    """Como si Django reescribiera el hash viejo encima de un restablecimiento."""
    usuaria.set_password(PROPIA)
    usuaria.save()
    assert not _entrar(PROPIA)[1]
    assert ContrasenaTemporal.objects.get().usada_en is None


def test_guardar_no_borra_una_temporal_que_no_le_toca(usuaria: User) -> None:
    for desde_temporal in (True, False):  # la temporal existe y no se ha usado
        with pytest.raises(cuentas.ContrasenaCambiada):
            cuentas.guardar_contrasena(usuaria, PROPIA, None, desde_temporal=desde_temporal)
    assert ContrasenaTemporal.objects.exists()
    ContrasenaTemporal.objects.update(usada_en=timezone.now(), hash_emitido="otro")
    with pytest.raises(cuentas.ContrasenaCambiada):
        cuentas.guardar_contrasena(usuaria, PROPIA, None, desde_temporal=True)


def test_restablecer_gana_a_un_alta_de_app_en_curso(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    cliente = Client()
    cliente.force_login(usuaria)
    cliente.get(CONFIGURAR)
    codigo = codigo_app(TOTPDevice.objects.get())
    real = sf.confirmar_app

    def intercalada(*args: Any, **kwargs: Any) -> Any:
        cuentas.restablecer("jefa_turno")
        return real(*args, **kwargs)

    with patch.object(sf, "confirmar_app", intercalada):
        assert cliente.post(CONFIGURAR, {"codigo": codigo})["Location"] == LOGIN
    assert not TOTPDevice.objects.filter(confirmed=True).exists()
    assert sf.respaldos_restantes(usuaria) == 0


def test_restablecer_gana_a_generar_respaldos_en_curso(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    cliente = cliente_verificado(usuaria)
    app = TOTPDevice.objects.get()
    real = sf.generar_respaldos

    def intercalada(*args: Any) -> Any:
        cuentas.restablecer("jefa_turno")
        return real(*args)

    with patch.object(sf, "generar_respaldos", intercalada):
        r = cliente.post(f"{VERIFICAR}respaldo/", {"codigo_actual": codigo_app(app)})
    assert r["Location"] == LOGIN
    assert sf.respaldos_restantes(usuaria) == 0


def test_limite_de_la_contrasena_actual_al_cambiarla(usuaria: User) -> None:
    ContrasenaTemporal.objects.all().delete()
    usuaria.set_password(PROPIA)
    usuaria.save()
    cliente = cliente_verificado(usuaria)
    ruta = f"{INDICE}password_change/"
    otra = "otro-girasol-77"
    buenos = {"old_password": PROPIA, "new_password1": otra, "new_password2": otra}
    # Una contraseña nueva inválida no cuenta como fallo de la actual.
    for _ in range(7):
        assert cliente.post(ruta, {**buenos, "new_password2": "x"}).status_code == 200
    for _ in range(5):
        assert cliente.post(ruta, {**buenos, "old_password": "mala"}).status_code == 200
    assert cliente.post(ruta, buenos)["Location"] == ruta
    assert User.objects.get(pk=usuaria.pk).check_password(PROPIA)
    assert _entrar(PROPIA)[1]  # no bloquea la entrada


def test_contrasena_no_sale_en_el_reporte_de_error_al_entrar(temporal: str) -> None:
    with patch.object(limites, "limpiar", side_effect=RuntimeError("fallo")):
        try:
            Client().post(LOGIN, {"username": "jefa_turno", "password": temporal})
        except RuntimeError as error:
            tb = error.__traceback__
            while tb is not None and (
                "/django/test/" in tb.tb_frame.f_code.co_filename
                or tb.tb_frame.f_code.co_filename == __file__
            ):
                tb = tb.tb_next
            reporte = ExceptionReporter(None, RuntimeError, error, tb).get_traceback_html()
    assert "EntradaAdminForm" in reporte or "forms.py" in reporte
    assert temporal not in reporte
