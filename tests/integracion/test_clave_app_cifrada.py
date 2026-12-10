"""La clave de la app del segundo factor va cifrada en la base (pendiente de seguridad).

Ordenadas por prioridad: que de verdad quede cifrada, que se siga pudiendo
entrar (también con claves viejas en claro), que una clave no sirva en otra
cuenta, y qué pasa si la llave falta o cambia. Datos ficticios.
"""

from __future__ import annotations

import base64
import subprocess
import sys
from binascii import unhexlify

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, override_settings
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.auditoria.models import Bitacora
from asistencia.seguridad import claves_app
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.comprobaciones import llaves
from asistencia.seguridad.models import AppCodigos
from tests.integracion.test_segundo_factor import (
    CLAVE,
    CONFIGURAR,
    VERIFICAR,
    _acceso,
    _entrar,
)
from tests.integracion.utiles import codigo_app

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

OTRA_LLAVE = base64.b64encode(b"k" * 32).decode()


@pytest.fixture
def root(db: None) -> User:
    return User.objects.create_superuser(username="root_prueba", password=CLAVE)


def _crudo(app: TOTPDevice) -> str:
    """Lo que de verdad hay en la columna, sin pasar por ningún modelo."""
    return str(TOTPDevice.objects.filter(pk=app.pk).values_list("key", flat=True).get())


def _entrar_con_app(app: TOTPDevice) -> Client:
    cliente = Client()
    assert _entrar(cliente) == 302
    cliente.post(VERIFICAR, {"codigo": codigo_app(app)})
    return cliente


# --- 1. Queda cifrada ------------------------------------------------------------


def test_app_nueva_queda_cifrada_y_se_puede_entrar(root: User) -> None:
    cliente = Client()
    _entrar(cliente)
    pagina = cliente.get(CONFIGURAR).content.decode()
    app = AppCodigos.objects.get()
    guardada = _crudo(app)
    assert guardada.startswith("c1:")
    legible = sf.clave_legible(app)  # la que ve el administrador para su app
    assert legible in pagina and legible not in guardada
    assert app.bin_key.hex() not in guardada
    cliente.post(CONFIGURAR, {"codigo": codigo_app(app)})
    assert _acceso(cliente)
    # Y para entrar otra vez (un código no se repite: se permite el mismo de nuevo).
    TOTPDevice.objects.update(last_t=-1)
    assert _acceso(_entrar_con_app(app))


def test_cada_cifrado_es_distinto(root: User) -> None:
    clave = "ab" * 20
    assert claves_app.cifrar(clave, root.pk) != claves_app.cifrar(clave, root.pk)


# --- 2. Claves viejas en claro --------------------------------------------------------


def test_clave_vieja_en_claro_sigue_sirviendo_y_se_cifra_al_usarla(root: User) -> None:
    vieja = TOTPDevice.objects.create(user=root, name="app", confirmed=True)  # sin cifrar
    assert not _crudo(vieja).startswith("c1:")
    clave = unhexlify(_crudo(vieja))
    assert _acceso(_entrar_con_app(vieja))
    # django-otp guarda la app al aceptar un código: ahí queda cifrada.
    assert _crudo(vieja).startswith("c1:")
    assert AppCodigos.objects.get(pk=vieja.pk).bin_key == clave


def test_comando_cifra_las_que_siguen_en_claro(root: User) -> None:
    otro = User.objects.create_superuser(username="otro_prueba", password=CLAVE)
    viejas = [TOTPDevice.objects.create(user=u, name="app", confirmed=True) for u in (root, otro)]
    claves = [unhexlify(_crudo(a)) for a in viejas]
    call_command("cifrar_segundo_factor")
    for app, clave in zip(viejas, claves, strict=True):
        assert _crudo(app).startswith("c1:")
        assert AppCodigos.objects.get(pk=app.pk).bin_key == clave
    [b] = Bitacora.objects.filter(accion="SEGUNDO_FACTOR_CIFRADO")
    assert b.detalle == {"apps": 2}
    assert all(c.hex() not in str(b.detalle) for c in claves)
    call_command("cifrar_segundo_factor")  # la segunda vez no hay nada que cifrar
    assert Bitacora.objects.filter(accion="SEGUNDO_FACTOR_CIFRADO").count() == 1


def test_comando_sin_llave_no_hace_nada(root: User) -> None:
    from django.core.management.base import CommandError

    vieja = TOTPDevice.objects.create(user=root, name="app", confirmed=True)
    with override_settings(SEGUNDO_FACTOR_LLAVE=""), pytest.raises(CommandError):
        call_command("cifrar_segundo_factor")
    assert not _crudo(vieja).startswith("c1:")


# --- 3. Una clave no sirve en otra cuenta ---------------------------------------------


def test_clave_cifrada_no_se_puede_pasar_a_otra_cuenta(root: User) -> None:
    otro = User.objects.create_superuser(username="otro_prueba", password=CLAVE)
    mia = AppCodigos.objects.create(user=root, name="app", confirmed=True)
    ajena = AppCodigos.objects.create(user=otro, name="app", confirmed=True)
    # Alguien con acceso a la base copia la clave cifrada de root a la otra cuenta.
    TOTPDevice.objects.filter(pk=ajena.pk).update(key=_crudo(mia))
    with pytest.raises(claves_app.ClaveIlegible):
        AppCodigos.objects.get(pk=ajena.pk).bin_key  # noqa: B018


# --- 4. Llave que falta o cambia ------------------------------------------------------


@pytest.mark.parametrize("llave", ["", OTRA_LLAVE])
def test_sin_la_llave_correcta_no_entra_con_la_app_pero_si_con_respaldo(
    root: User, llave: str
) -> None:
    app = AppCodigos.objects.create(user=root, name="app", confirmed=True)
    codigo = codigo_app(app)
    respaldo = sf.generar_respaldos(root, None)[0]
    with override_settings(SEGUNDO_FACTOR_LLAVE=llave):
        cliente = Client()
        _entrar(cliente)
        r = cliente.post(VERIFICAR, {"codigo": codigo})
        assert r.status_code == 200 and not _acceso(cliente)  # rechazado, sin error 500
        cliente.post(VERIFICAR, {"codigo": respaldo})
        assert _acceso(cliente)


def test_app_pendiente_con_otra_llave_se_reemplaza(root: User) -> None:
    cliente = Client()
    _entrar(cliente)
    cliente.get(CONFIGURAR)
    vieja = AppCodigos.objects.get(confirmed=False)
    with override_settings(SEGUNDO_FACTOR_LLAVE=OTRA_LLAVE):
        assert cliente.get(CONFIGURAR).status_code == 200
        nueva = AppCodigos.objects.get(confirmed=False)
        assert nueva.pk != vieja.pk and sf.legible(nueva)


def test_sin_llave_se_guarda_como_antes(root: User) -> None:
    with override_settings(SEGUNDO_FACTOR_LLAVE=""):
        app = AppCodigos.objects.create(user=root, name="app", confirmed=True)
        assert not _crudo(app).startswith("c1:")
        assert _acceso(_entrar_con_app(app))


def test_check_deploy_avisa_si_faltan_llaves() -> None:
    with override_settings(SEGUNDO_FACTOR_LLAVE="", REPORTES_LLAVE=""):
        assert {a.id for a in llaves()} == {"asistencia.W001", "asistencia.W002"}
    assert llaves() == []


@pytest.mark.parametrize("variable", ["SEGUNDO_FACTOR_LLAVE", "REPORTES_LLAVE"])
@pytest.mark.parametrize("valor", ["corta", "no es base64!!", base64.b64encode(b"x" * 16).decode()])
def test_llave_mal_formada_no_deja_arrancar(variable: str, valor: str) -> None:
    import os

    # Ajustes de desarrollo: los de pruebas fijan las llaves y pisarían este valor.
    entorno = os.environ | {variable: valor, "DJANGO_SETTINGS_MODULE": "config.settings.dev"}
    r = subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        env=entorno,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode != 0
    assert f"{variable} debe ser de 32 bytes en base64." in r.stderr


@pytest.mark.parametrize("alterada", ["c1:", "c1:no-es-base64!!", "c1:AAAA", "c1:" + "A" * 64])
def test_clave_alterada_en_la_base_no_da_error(root: User, alterada: str) -> None:
    app = AppCodigos.objects.create(user=root, name="app", confirmed=True)
    respaldo = sf.generar_respaldos(root, None)[0]
    TOTPDevice.objects.filter(pk=app.pk).update(key=alterada)
    assert not sf.legible(AppCodigos.objects.get(pk=app.pk))
    cliente = Client()
    _entrar(cliente)
    r = cliente.post(VERIFICAR, {"codigo": "123456"})
    assert r.status_code == 200 and not _acceso(cliente)
    cliente.post(VERIFICAR, {"codigo": respaldo})
    assert _acceso(cliente)
