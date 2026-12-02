"""Admin: generar código (se muestra una vez) y revocar, con permisos y bitácora."""

from __future__ import annotations

import re
from importlib import import_module

import pytest
from django import forms
from django.conf import settings
from django.contrib import admin as admin_django
from django.contrib.auth.models import Permission, User
from django.contrib.sessions.models import Session
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Puesto
from asistencia.dispositivos import servicios
from asistencia.dispositivos.models import CodigoActivacion, Dispositivo
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

BASE = f"/{settings.ADMIN_RUTA}dispositivos/"
GENERAR = f"{BASE}codigoactivacion/add/"
CODIGOS = f"{BASE}codigoactivacion/"
CELULARES = f"{BASE}dispositivo/"


def _cliente(*permisos: str, staff: bool = True) -> Client:
    usuario = User.objects.create_user(username="usuario_prueba", password=None, is_staff=staff)
    usuario.user_permissions.set(Permission.objects.filter(codename__in=permisos))
    return cliente_verificado(usuario)


def test_generar_muestra_el_codigo_una_sola_vez(puesto: Puesto) -> None:
    cliente = _cliente("add_codigoactivacion", "view_codigoactivacion")
    assert cliente.get(GENERAR).status_code == 200
    r = cliente.post(GENERAR, {"puesto": puesto.pk})
    assert r.status_code == 200
    assert "no-store" in r["Cache-Control"]
    hallado = re.search(r"\b[2-9A-HJ-NP-Z]{8}\b(?=</strong>)", r.content.decode())
    assert hallado is not None
    codigo = hallado.group()
    assert Bitacora.objects.get().actor == User.objects.get(username="usuario_prueba")
    # No queda en mensajes, sesión, cookies ni en las demás páginas.
    assert codigo not in str(r.cookies)
    assert all(codigo not in str(s.get_decoded()) for s in Session.objects.all())
    registro = CodigoActivacion.objects.get()
    for ruta in (GENERAR, CODIGOS, f"{CODIGOS}{registro.pk}/change/"):
        assert codigo not in cliente.get(ruta, follow=True).content.decode()
    assert servicios.activar(codigo).dispositivo.puesto == puesto


def test_generar_con_get_no_crea_nada(puesto: Puesto) -> None:
    r = _cliente("add_codigoactivacion").get(GENERAR, {"puesto": puesto.pk})
    assert r.status_code == 200
    assert not CodigoActivacion.objects.exists()


def test_puesto_inactivo_no_se_puede_elegir(puesto: Puesto) -> None:
    Puesto.objects.update(activo=False)
    r = _cliente("add_codigoactivacion").post(GENERAR, {"puesto": puesto.pk})
    assert r.status_code == 200
    assert not CodigoActivacion.objects.exists()


@pytest.mark.parametrize(
    ("permisos", "staff", "estado"),
    [
        (["view_codigoactivacion"], True, 403),
        (["change_codigoactivacion"], True, 403),
        (["add_codigoactivacion"], False, 302),  # al inicio de sesión
    ],
)
def test_generar_sin_permiso(puesto: Puesto, permisos: list[str], staff: bool, estado: int) -> None:
    r = _cliente(*permisos, staff=staff).post(GENERAR, {"puesto": puesto.pk})
    assert r.status_code == estado
    assert not CodigoActivacion.objects.exists()


def test_generar_exige_csrf(puesto: Puesto) -> None:
    normal = _cliente("add_codigoactivacion")
    estricto = Client(enforce_csrf_checks=True)
    estricto.cookies = normal.cookies
    assert estricto.post(GENERAR, {"puesto": puesto.pk}).status_code == 403
    assert not CodigoActivacion.objects.exists()


def _revocar(cliente: Client, d: Dispositivo) -> int:
    return cliente.post(
        CELULARES,
        {"action": "revocar_celulares", "_selected_action": [str(d.pk)], "confirmar": "si"},
    ).status_code


def test_revocar_desde_el_admin(dispositivo: Dispositivo) -> None:
    cliente = _cliente("view_dispositivo", "change_dispositivo")
    assert _revocar(cliente, dispositivo) == 302
    dispositivo.refresh_from_db()
    assert dispositivo.revocado
    b = Bitacora.objects.get()
    assert (b.accion, b.ip) == ("CELULAR_REVOCADO", "127.0.0.1")


def test_revocar_sin_permiso(dispositivo: Dispositivo) -> None:
    _revocar(_cliente("view_dispositivo"), dispositivo)
    dispositivo.refresh_from_db()
    assert not dispositivo.revocado


def test_solo_lectura_aun_para_superusuario(dispositivo: Dispositivo) -> None:
    root = User.objects.create_superuser(username="root_prueba", password=None)
    cliente = cliente_verificado(root)
    assert cliente.get(f"{CELULARES}add/").status_code == 403
    cambio = f"{CELULARES}{dispositivo.pk}/change/"
    pagina = cliente.get(cambio)
    assert pagina.status_code == 200
    assert dispositivo.token_hash not in pagina.content.decode()
    assert cliente.post(cambio, {"nombre": "Otro"}).status_code == 403
    assert cliente.post(f"{CELULARES}{dispositivo.pk}/delete/", {"post": "yes"}).status_code == 403
    cliente.post(
        CELULARES,
        {"action": "delete_selected", "_selected_action": [dispositivo.pk], "post": "yes"},
    )
    assert Dispositivo.objects.filter(pk=dispositivo.pk, nombre="Celular 1").exists()


def test_el_admin_solo_expone_celulares_y_codigos() -> None:
    import_module("config.urls")
    assert set(admin_django.site._registry) == {Dispositivo, CodigoActivacion}


def test_revocar_pide_confirmacion_con_la_lista(dispositivo: Dispositivo) -> None:
    cliente = _cliente("view_dispositivo", "change_dispositivo")
    datos = {"action": "revocar_celulares", "_selected_action": [str(dispositivo.pk)]}
    r = cliente.post(CELULARES, datos)
    assert r.status_code == 200
    assert str(dispositivo.pk) in r.content.decode()
    assert "Celular 1 (Puesto 1)" in r.content.decode()
    dispositivo.refresh_from_db()
    assert not dispositivo.revocado


def test_seleccionar_todo_tambien_pide_confirmacion(dispositivo: Dispositivo) -> None:
    cliente = _cliente("view_dispositivo", "change_dispositivo")
    datos = {
        "action": "revocar_celulares",
        "_selected_action": [str(dispositivo.pk)],
        "select_across": "1",
    }
    assert cliente.post(CELULARES, datos).status_code == 200
    dispositivo.refresh_from_db()
    assert not dispositivo.revocado


def test_el_selector_muestra_el_puesto_completo(puesto: Puesto) -> None:
    from asistencia.dispositivos.admin import GenerarCodigoForm

    campo = GenerarCodigoForm().fields["puesto"]
    assert isinstance(campo, forms.ModelChoiceField)
    etiquetas = [campo.label_from_instance(p) for p in Puesto.objects.all()]
    assert etiquetas == ["Puesto 1 (Servicio ficticio / Ciudad ficticia, Zona ficticia)"]
