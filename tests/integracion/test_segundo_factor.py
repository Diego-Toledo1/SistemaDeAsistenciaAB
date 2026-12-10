"""El admin exige contraseña y segundo factor (D-033 a D-035)."""

from __future__ import annotations

import logging
import re
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from asistencia.auditoria.models import Bitacora
from asistencia.seguridad import limites
from asistencia.seguridad import segundo_factor as sf
from asistencia.seguridad.models import AppCodigos, CodigoRespaldo, LimiteIntentos
from tests.integracion.utiles import cliente_verificado, codigo_app, codigo_malo

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

INDICE = f"/{settings.ADMIN_RUTA}"
LOGIN = f"{INDICE}login/"
VERIFICAR = f"{INDICE}segundo-factor/"
CONFIGURAR = f"{VERIFICAR}configurar/"
RESPALDO = f"{VERIFICAR}respaldo/"
LIMITE_DIA = settings.LIMITES_INTENTOS["admin_2fa_dia"]
CLAVE = "contrasena-ficticia-larga"


@pytest.fixture
def root(db: None) -> User:
    return User.objects.create_superuser(username="root_prueba", password=CLAVE)


@pytest.fixture
def app(root: User) -> TOTPDevice:
    return TOTPDevice.objects.create(user=root, name="app", confirmed=True)


def _entrar(cliente: Client, clave: str = CLAVE, usuario: str = "root_prueba") -> int:
    return cliente.post(LOGIN, {"username": usuario, "password": clave}).status_code


def _con_contrasena(root: User) -> Client:
    cliente = Client()
    cliente.force_login(root)
    return cliente


def _acceso(cliente: Client) -> bool:
    return cliente.get(INDICE).status_code == 200


def test_solo_contrasena_no_da_acceso(root: User, app: TOTPDevice) -> None:
    cliente = Client()
    assert _entrar(cliente) == 302
    for ruta in ("", "password_change/", "dispositivos/dispositivo/"):
        assert cliente.get(INDICE + ruta).status_code == 302
    assert cliente.get(LOGIN)["Location"] == VERIFICAR
    assert cliente.get(RESPALDO)["Location"] == VERIFICAR
    # No puede registrar otra app para saltarse la que ya existe.
    assert cliente.get(CONFIGURAR)["Location"] == VERIFICAR
    assert cliente.post(CONFIGURAR, {"codigo": "000000"})["Location"] == VERIFICAR
    assert TOTPDevice.objects.count() == 1


@pytest.mark.parametrize("ruta", [VERIFICAR, CONFIGURAR, RESPALDO])
def test_sin_contrasena_o_sin_ser_admin(ruta: str, admin: User) -> None:
    for cliente in (Client(), _con_contrasena(admin)):  # `admin` de prueba no es staff
        assert cliente.get(ruta)["Location"] == LOGIN
        assert cliente.post(ruta, {"codigo": "123456"})["Location"] == LOGIN


def test_codigo_correcto_da_acceso_y_cambia_la_sesion(root: User, app: TOTPDevice) -> None:
    cliente = _con_contrasena(root)
    antes = cliente.session.session_key
    assert cliente.post(VERIFICAR, {"codigo": codigo_app(app)})["Location"] == INDICE
    assert _acceso(cliente)
    assert cliente.session.session_key != antes
    assert Bitacora.objects.get(accion="ACCESO_ADMIN").actor == root


def test_codigo_de_app_no_se_reutiliza(root: User, app: TOTPDevice) -> None:
    codigo = codigo_app(app)
    _con_contrasena(root).post(VERIFICAR, {"codigo": codigo})
    otro = _con_contrasena(root)
    otro.post(VERIFICAR, {"codigo": codigo})
    assert not _acceso(otro)


def test_codigo_de_otro_usuario_no_sirve(root: User, app: TOTPDevice) -> None:
    ajeno = User.objects.create_superuser(username="otro_prueba", password=CLAVE)
    app_ajena = TOTPDevice.objects.create(user=ajeno, name="app", confirmed=True)
    ajeno_respaldo = sf.generar_respaldos(ajeno, None)[0]
    for codigo in (codigo_app(app_ajena), ajeno_respaldo):
        cliente = _con_contrasena(root)
        cliente.post(VERIFICAR, {"codigo": codigo})
        assert not _acceso(cliente)


def test_limite_del_segundo_factor(root: User, app: TOTPDevice) -> None:
    for _ in range(5):
        malo = {"codigo": codigo_malo(app)}
        assert _con_contrasena(root).post(VERIFICAR, malo).status_code == 200
    cliente = _con_contrasena(root)
    assert cliente.post(VERIFICAR, {"codigo": codigo_app(app)}).status_code == 429
    assert not _acceso(cliente)
    assert Bitacora.objects.get(accion="ACCESO_BLOQUEADO").detalle == {"ambito": "admin_2fa"}


def test_repetir_la_contrasena_no_reinicia_el_limite_del_segundo_factor(
    root: User, app: TOTPDevice
) -> None:
    for _ in range(5):
        cliente = Client()
        assert _entrar(cliente) == 302
        cliente.post(VERIFICAR, {"codigo": codigo_malo(app)})
    assert cliente.post(VERIFICAR, {"codigo": codigo_app(app)}).status_code == 429


@pytest.mark.parametrize("usuario", ["root_prueba", "no_existe"])
def test_limite_de_contrasena_igual_exista_o_no(root: User, usuario: str) -> None:
    for _ in range(5):
        r = Client().post(LOGIN, {"username": usuario, "password": "mala"})
        assert "Demasiados intentos" not in r.content.decode()
    r = Client().post(LOGIN, {"username": usuario, "password": CLAVE})
    assert r.status_code == 200
    assert "Demasiados intentos. Espera 15 minutos" in r.content.decode()
    b = Bitacora.objects.get(accion="ACCESO_BLOQUEADO")
    assert b.objeto_id == (str(root.pk) if usuario == "root_prueba" else "")


def test_mayusculas_no_evitan_el_limite(root: User) -> None:
    for u in ("ROOT_prueba", "Root_Prueba", "ROOT_PRUEBA", "rOOt_prueba", "root_PRUEBA"):
        _entrar(Client(), "mala", u)
    assert _entrar(Client()) == 200  # bloqueada: no redirige
    assert Bitacora.objects.get(accion="ACCESO_BLOQUEADO").objeto_id == str(root.pk)


def test_contrasena_correcta_reinicia_su_contador(root: User) -> None:
    for _ in range(2):
        for _ in range(4):
            _entrar(Client(), "mala")
        assert _entrar(Client()) == 302


def test_configurar_por_primera_vez(root: User) -> None:
    cliente = Client()
    _entrar(cliente)
    assert cliente.get(VERIFICAR)["Location"] == CONFIGURAR
    pagina = cliente.get(CONFIGURAR)
    assert "no-store" in pagina["Cache-Control"]
    app = AppCodigos.objects.get()
    assert sf.clave_legible(app) in pagina.content.decode()
    assert not _acceso(cliente)  # sin confirmar no vale
    r = cliente.post(CONFIGURAR, {"codigo": codigo_app(app)})
    codigos = re.findall(r"<code[^>]*>([^<]+)</code>", r.content.decode())
    assert len(codigos) == len(set(codigos)) == 10
    assert _acceso(cliente)
    volcado = str(list(Bitacora.objects.values())) + str(list(CodigoRespaldo.objects.values()))
    assert all(c.replace("-", "") not in volcado and c not in volcado for c in codigos)
    assert codigos[0] not in cliente.get(RESPALDO).content.decode()


def test_clave_pendiente_no_se_comparte_entre_sesiones(root: User) -> None:
    victima, otro = _con_contrasena(root), _con_contrasena(root)
    victima.get(CONFIGURAR)
    clave = sf.clave_legible(AppCodigos.objects.get())
    assert clave not in otro.get(CONFIGURAR).content.decode()
    assert clave not in otro.post(CONFIGURAR, {"codigo": "000000"}).content.decode()


def test_configuracion_simultanea_solo_gana_la_primera(root: User) -> None:
    a, b = _con_contrasena(root), _con_contrasena(root)
    a.get(CONFIGURAR)
    app_a = TOTPDevice.objects.get()
    b.get(CONFIGURAR)
    app_b = TOTPDevice.objects.exclude(pk=app_a.pk).get()
    codigo_b = codigo_app(app_b)
    a.post(CONFIGURAR, {"codigo": codigo_app(app_a)})
    b.post(CONFIGURAR, {"codigo": codigo_b})
    assert _acceso(a) and not _acceso(b)
    assert TOTPDevice.objects.get() == app_a
    with pytest.raises(sf.YaConfigurado):
        sf.confirmar_app(root, app_b, app_de_sesion=None, ip=None)


def test_respaldo_de_un_solo_uso(root: User, app: TOTPDevice) -> None:
    codigo = sf.generar_respaldos(root, None)[0]
    cliente = _con_contrasena(root)
    r = cliente.post(VERIFICAR, {"codigo": codigo.lower()})
    assert r["Location"] == CONFIGURAR
    assert _acceso(cliente)
    assert sf.respaldos_restantes(root) == 9
    assert Bitacora.objects.filter(accion="CODIGO_RESPALDO_USADO").count() == 1
    otro = _con_contrasena(root)
    otro.post(VERIFICAR, {"codigo": codigo})
    assert not _acceso(otro)


def test_cambiar_de_celular_saca_a_la_app_anterior(root: User, app: TOTPDevice) -> None:
    vieja = cliente_con_app(root, app)
    codigo, segundo, sin_usar, *_ = sf.generar_respaldos(root, None)
    cliente = _con_contrasena(root)
    cliente.post(VERIFICAR, {"codigo": codigo})
    cliente.get(CONFIGURAR)
    nueva = TOTPDevice.objects.get(confirmed=False)
    assert (
        cliente.post(
            CONFIGURAR, {"codigo": codigo_app(nueva), "codigo_actual": segundo}
        ).status_code
        == 200
    )
    assert TOTPDevice.objects.get() == nueva
    assert _acceso(cliente) and not _acceso(vieja)
    assert not sf.usar_respaldo(root, sin_usar, None)


def cliente_con_app(root: User, app: TOTPDevice) -> Client:
    cliente = _con_contrasena(root)
    cliente.post(VERIFICAR, {"codigo": codigo_app(app)})
    assert _acceso(cliente)
    return cliente


def test_generar_respaldos_anula_los_anteriores(root: User) -> None:
    usado, viejo, *_ = sf.generar_respaldos(root, None)
    cliente = cliente_verificado(root)
    assert cliente.get(RESPALDO).status_code == 200
    assert sf.respaldos_restantes(root) == 10
    r = cliente.post(RESPALDO, {"codigo_actual": usado})
    assert r.content.decode().count("<code") == 10
    assert not sf.usar_respaldo(root, viejo, None)


@pytest.mark.parametrize("ruta", [VERIFICAR, CONFIGURAR, RESPALDO])
def test_exigen_csrf(root: User, ruta: str) -> None:
    estricto = Client(enforce_csrf_checks=True)
    estricto.force_login(root)
    assert estricto.post(ruta, {"codigo": "123456"}).status_code == 403


def test_usuario_desactivado_pierde_el_acceso(root: User) -> None:
    cliente = cliente_verificado(root)
    assert _acceso(cliente)
    User.objects.filter(pk=root.pk).update(is_active=False)
    assert not _acceso(cliente)
    assert cliente.get(VERIFICAR)["Location"] == LOGIN


def test_app_cambiada_por_otra_sesion_no_deja_la_cuenta_sin_app(
    root: User, app: TOTPDevice
) -> None:
    """Dos sesiones verificadas con la misma app confirman apps nuevas a la vez."""
    a, b = (TOTPDevice.objects.create(user=root, name="app", confirmed=False) for _ in range(2))
    sesion = app.pk
    sf.confirmar_app(root, a, app_de_sesion=sesion, ip=None)
    with pytest.raises(sf.YaConfigurado):
        sf.confirmar_app(root, b, app_de_sesion=sesion, ip=None)
    # Aunque la sesión sea la vigente, una app pendiente ya borrada no se confirma.
    with pytest.raises(sf.YaConfigurado):
        sf.confirmar_app(root, b, app_de_sesion=a.pk, ip=None)
    vigente = sf.app_de(root)
    assert vigente is not None and vigente.pk == a.pk


def test_salir_con_el_segundo_factor_pendiente(root: User, app: TOTPDevice) -> None:
    cliente = Client()
    _entrar(cliente)
    assert "Salir" in cliente.get(VERIFICAR).content.decode()
    cliente.post(f"{INDICE}logout/")
    assert cliente.get(VERIFICAR)["Location"] == LOGIN


def test_salir_exige_post_y_csrf(root: User) -> None:
    estricto = Client(enforce_csrf_checks=True)
    estricto.force_login(root)
    assert estricto.post(f"{INDICE}logout/").status_code == 403
    assert estricto.get(f"{INDICE}logout/").status_code == 405


def test_sesion_pendiente_corta_y_normal_tras_verificar(root: User, app: TOTPDevice) -> None:
    cliente = Client()
    _entrar(cliente)
    assert cliente.session.get_expiry_age() == 600
    cliente.post(VERIFICAR, {"codigo": codigo_app(app)})
    assert _acceso(cliente)
    assert cliente.session.get_expiry_age() == settings.SESSION_COOKIE_AGE


def test_paginas_pendientes_no_muestran_el_menu(root: User, app: TOTPDevice) -> None:
    cliente = _con_contrasena(root)
    assert "dispositivos/dispositivo" not in cliente.get(VERIFICAR).content.decode()


def test_cada_fallo_queda_en_el_log_sin_lo_escrito(
    root: User, app: TOTPDevice, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    _entrar(Client(), "clave-mala-visible")
    _entrar(Client(), "otra", "usuario-inventado")
    cliente = Client()
    _entrar(cliente)
    cliente.post(VERIFICAR, {"codigo": "CODIGOMALO"})
    assert f"Contraseña de administrador rechazada (cuenta={root.pk}," in caplog.text
    assert f"falta el segundo factor (cuenta={root.pk}," in caplog.text
    assert f"Segundo factor rechazado (cuenta={root.pk}," in caplog.text
    for texto in ("clave-mala-visible", "usuario-inventado", "CODIGOMALO", CLAVE):
        assert texto not in caplog.text


@pytest.mark.parametrize("actual", [None, "", "000000", "ABCDEFGHJK"])
def test_cambios_exigen_el_codigo_actual(root: User, app: TOTPDevice, actual: str | None) -> None:
    viejo = sf.generar_respaldos(root, None)[0]
    cliente = cliente_con_app(root, app)
    datos = {} if actual is None else {"codigo_actual": actual}
    assert "<code" not in cliente.post(RESPALDO, datos).content.decode()
    cliente.get(CONFIGURAR)
    nueva = TOTPDevice.objects.get(confirmed=False)
    r = cliente.post(CONFIGURAR, {"codigo": codigo_app(nueva), **datos})
    assert "<code" not in r.content.decode()
    vigente = sf.app_de(root)
    assert vigente is not None and vigente.pk == app.pk
    assert sf.usar_respaldo(root, viejo, None)


def test_codigo_nuevo_malo_no_gasta_el_de_respaldo(root: User, app: TOTPDevice) -> None:
    respaldo = sf.generar_respaldos(root, None)[0]
    cliente = cliente_con_app(root, app)
    cliente.get(CONFIGURAR)
    cliente.post(CONFIGURAR, {"codigo": "ABCDE", "codigo_actual": respaldo})
    assert sf.respaldos_restantes(root) == 10


def test_limite_tambien_al_generar_respaldos(root: User, app: TOTPDevice) -> None:
    respaldo = sf.generar_respaldos(root, None)[0]
    cliente = cliente_con_app(root, app)
    for _ in range(5):
        assert cliente.post(RESPALDO, {"codigo_actual": "ABCDE"}).status_code == 200
    assert cliente.post(RESPALDO, {"codigo_actual": respaldo}).status_code == 429
    assert sf.respaldos_restantes(root) == 10


@pytest.mark.parametrize("sesion", [None, -1])
def test_app_pendiente_no_reemplaza_a_la_vigente_desde_otra_sesion(
    root: User, app: TOTPDevice, sesion: int | None
) -> None:
    pendiente = TOTPDevice.objects.create(user=root, name="app", confirmed=False)
    with pytest.raises(sf.YaConfigurado):
        sf.confirmar_app(root, pendiente, app_de_sesion=sesion, ip=None)
    vigente = sf.app_de(root)
    assert vigente is not None and vigente.pk == app.pk


def test_bloqueo_de_la_app_no_impide_el_respaldo(root: User, app: TOTPDevice) -> None:
    respaldo = sf.generar_respaldos(root, None)[0]
    for _ in range(6):
        _con_contrasena(root).post(VERIFICAR, {"codigo": codigo_malo(app)})
    cliente = _con_contrasena(root)
    cliente.post(VERIFICAR, {"codigo": respaldo})
    assert _acceso(cliente)


def test_limite_de_respaldos(root: User, app: TOTPDevice) -> None:
    respaldo = sf.generar_respaldos(root, None)[0]
    for _ in range(5):
        _con_contrasena(root).post(VERIFICAR, {"codigo": "ABCDE"})
    cliente = _con_contrasena(root)
    assert cliente.post(VERIFICAR, {"codigo": respaldo}).status_code == 429
    assert sf.respaldos_restantes(root) == 10
    # La app se cuenta aparte.
    cliente.post(VERIFICAR, {"codigo": codigo_app(app)})
    assert _acceso(cliente)


def test_codigo_correcto_tras_varios_fallos_se_acepta_al_momento(
    root: User, app: TOTPDevice
) -> None:
    """Regresión: la espera interna de django-otp rechazaba un código correcto."""
    for _ in range(4):
        assert sf.comprobar(root, app, codigo_malo(app), None).error
    assert sf.comprobar(root, app, codigo_app(app), None).correcto


def _fallar(root: User, app: TOTPDevice, veces: int, cada_min: int = 16) -> list[sf.Resultado]:
    """Fallos espaciados para no tocar el límite de 15 minutos; empiezan ahora."""
    inicio = timezone.now()
    resultados = []
    for i in range(veces):
        momento = inicio + timedelta(minutes=i * cada_min)
        with patch("asistencia.seguridad.limites.timezone.now", return_value=momento):
            resultados.append(sf.comprobar(root, app, codigo_malo(app), None).resultado)
    return resultados


def test_tope_diario_de_la_app(root: User, app: TOTPDevice) -> None:
    respaldo = sf.generar_respaldos(root, None)[0]
    assert _fallar(root, app, 20) == [sf.Resultado.INCORRECTO] * 20
    ultimo = timezone.now() + timedelta(minutes=19 * 16)
    bloqueos = Bitacora.objects.filter(accion="ACCESO_BLOQUEADO")
    assert [b.detalle for b in bloqueos] == [{"ambito": "admin_2fa_dia"}]

    def intento(horas: float, texto: str) -> sf.Resultado:
        momento = ultimo + timedelta(hours=horas)
        with patch("asistencia.seguridad.limites.timezone.now", return_value=momento):
            return sf.comprobar(root, app, texto, None).resultado

    assert intento(1, codigo_app(app)) is sf.Resultado.BLOQUEADO
    assert intento(23.9, codigo_app(app)) is sf.Resultado.BLOQUEADO
    assert intento(23.9, respaldo) is sf.Resultado.RESPALDO
    assert intento(24.1, codigo_app(app)) is sf.Resultado.APP


def test_entrar_bien_no_reinicia_el_tope_diario_ni_lo_gasta(root: User, app: TOTPDevice) -> None:
    _fallar(root, app, 19)
    despues = timezone.now() + timedelta(hours=6)
    with patch("asistencia.seguridad.limites.timezone.now", return_value=despues):
        assert sf.comprobar(root, app, codigo_app(app), None).correcto  # intento 20
        fallo_20 = sf.comprobar(root, app, codigo_malo(app), None)
        assert fallo_20.resultado is sf.Resultado.INCORRECTO  # el acierto no contó
        bloqueado = sf.comprobar(root, app, codigo_malo(app), None)
    assert bloqueado.resultado is sf.Resultado.BLOQUEADO
    assert "código de respaldo" in bloqueado.error


def test_limite_al_configurar_la_app(root: User) -> None:
    cliente = _con_contrasena(root)
    cliente.get(CONFIGURAR)
    nueva = TOTPDevice.objects.get()
    for _ in range(5):
        assert cliente.post(CONFIGURAR, {"codigo": codigo_malo(nueva)}).status_code == 200
    assert cliente.post(CONFIGURAR, {"codigo": codigo_app(nueva)}).status_code == 429
    assert sf.app_de(root) is None


def test_accesos_correctos_no_consumen_ningun_limite(root: User, app: TOTPDevice) -> None:
    for _ in range(25):
        TOTPDevice.objects.update(last_t=-1)  # permite repetir el mismo código
        assert sf.comprobar(root, app, codigo_app(app), None).correcto


def test_bloqueo_corto_no_gasta_el_tope_diario(root: User, app: TOTPDevice) -> None:
    for _ in range(30):
        sf.comprobar(root, app, codigo_malo(app), None)
    fila = LimiteIntentos.objects.get(clave_hash=limites._hash("admin_2fa_dia", str(root.pk)))
    assert len(fila.momentos) == 5


def test_con_tope_diario_el_aviso_siempre_es_el_respaldo(root: User, app: TOTPDevice) -> None:
    with patch.dict(settings.LIMITES_INTENTOS, admin_2fa_dia={**LIMITE_DIA, "intentos": 2}):
        for _ in range(2):
            sf.comprobar(root, app, codigo_malo(app), None)
        errores = {sf.comprobar(root, app, codigo_malo(app), None).error for _ in range(8)}
    assert len(errores) == 1 and "código de respaldo" in errores.pop()


def test_repetir_la_contrasena_no_acorta_una_sesion_verificada(root: User, app: TOTPDevice) -> None:
    cliente = cliente_con_app(root, app)
    _entrar(cliente)
    assert _acceso(cliente)
    assert cliente.session.get_expiry_age() == settings.SESSION_COOKIE_AGE


def test_sesion_que_pierde_su_app_se_acorta(root: User, app: TOTPDevice) -> None:
    cliente = cliente_con_app(root, app)
    app.delete()
    cliente.get(VERIFICAR)
    assert not _acceso(cliente)
    assert cliente.session.get_expiry_age() == 600
