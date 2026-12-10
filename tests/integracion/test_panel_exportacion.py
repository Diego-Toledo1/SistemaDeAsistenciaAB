"""Panel, parte 9c: exportar Excel y PDF cifrados (P-006, D-143, D-144).

Ordenadas por prioridad:
1. Cifrado correcto (AES-256 en los dos formatos; ida y vuelta; contraseña mala no abre).
2. Nada sin cifrar toca el disco.
3. La contraseña: nunca en bitácora, logs, nombres ni cabeceras; guardada cifrada y por mes.
4. Flujo y permisos: solo verificado y sin cambios, solo el dueño, CSRF, métodos.
5. Contenido: inyección de fórmulas y de etiquetas, reporte anual.
Datos ficticios.
"""

# Las fixtures se importan de test_panel_verificacion y pytest las inyecta como
# parámetros con el mismo nombre: eso es lo que F811 marca.
# ruff: noqa: F811

from __future__ import annotations

import base64
import builtins
import io
import logging
import os
import re
import zipfile
from datetime import UTC, date, datetime, timedelta
from typing import Any

import msoffcrypto
import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.contrib.auth.models import User
from django.http import HttpRequest
from django.test import Client, override_settings
from msoffcrypto.format.ooxml import OOXMLFile
from pypdf import PdfReader

from asistencia.auditoria.models import Bitacora
from asistencia.personal.models import Empleado
from asistencia.reportes import contrasenas, excel, pdf
from asistencia.reportes import exportacion as ex
from asistencia.reportes import verificacion as ver
from asistencia.reportes.models import ContrasenaMensual, VerificacionReporte
from tests.integracion.test_panel_reportes import Datos
from tests.integracion.test_panel_verificacion import (  # noqa: F401 (fixtures)
    INICIO,
    Reloj,
    _confirmar,
    _iniciar,
    _todo_listo,
    cliente,
    datos,
    escenario,
    jefe,
    reloj,
)
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

FORMATO_CLAVE = re.compile(r"\A[A-HJKMNP-Z2-9]{4}(-[A-HJKMNP-Z2-9]{4}){3}\Z")


def _verificado(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado], **extra: str
) -> VerificacionReporte:
    v = _iniciar(cliente, datos, **extra)
    reporte = ver.reporte_de(v, Reloj.ahora)
    assert reporte is not None
    estado = ver.estado_de(v, reporte, Reloj.ahora)
    ids = [p.persona.empleado_id for p in estado.personas]
    _todo_listo(cliente, v, list(Empleado.objects.filter(pk__in=ids)))
    assert "Listo: el reporte quedó verificado." in _confirmar(cliente, v)
    v.refresh_from_db()
    return v


def _bajar(cliente: Client, v: VerificacionReporte, formato: str) -> Any:
    return cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/{formato}/")


def _clave() -> str:
    año, mes = contrasenas.mes_de(Reloj.ahora)
    return contrasenas.del_mes(año, mes)


def _abrir_excel(cifrado: bytes, clave: str) -> bytes:
    f = msoffcrypto.OfficeFile(io.BytesIO(cifrado))
    f.load_key(password=clave)
    salida = io.BytesIO()
    f.decrypt(salida)
    return salida.getvalue()


def _texto_excel(plano: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(plano)) as z:
        return "".join(
            z.read(n).decode() for n in z.namelist() if n.startswith("xl/") and n.endswith(".xml")
        )


# --- 1. Cifrado correcto ---------------------------------------------------------


def test_excel_aes_256_ida_y_vuelta(datos: Datos, escenario: dict[str, Empleado]) -> None:
    from asistencia.dominio.periodos import TipoPeriodo, periodo_de
    from asistencia.reportes import contenido as c

    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    reporte = c.armar(
        datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, INICIO.date()), INICIO
    )
    plano = excel.libro(reporte, "admin, hoy")
    assert plano[:2] == b"PK"  # un .xlsx sin cifrar es un ZIP
    cifrado = excel.cifrar(plano, "Clave-De-Prueba-1")
    assert cifrado[:8] == bytes.fromhex("D0CF11E0A1B11AE1")  # contenedor cifrado de Office
    archivo = msoffcrypto.OfficeFile(io.BytesIO(cifrado))
    assert archivo.is_encrypted()
    info = archivo.file.openstream("EncryptionInfo").read()[8:].decode()
    datos_llave = re.search(r"<keyData[^>]*>", info)
    assert datos_llave is not None
    assert 'cipherAlgorithm="AES"' in datos_llave.group(0)
    assert 'keyBits="256"' in datos_llave.group(0)
    assert 'hashAlgorithm="SHA512"' in datos_llave.group(0)
    # Ida y vuelta con la misma librería: el mismo archivo, byte por byte.
    assert _abrir_excel(cifrado, "Clave-De-Prueba-1") == plano
    assert "Ceci Faltas Ficticia" in _texto_excel(plano)
    for mala in ("", "clave-de-prueba-1", "Clave-De-Prueba-2"):
        with pytest.raises(Exception):  # noqa: B017 (la librería lanza varias)
            _abrir_excel(cifrado, mala)


def test_pdf_aes_256_ida_y_vuelta(datos: Datos, escenario: dict[str, Empleado]) -> None:
    from asistencia.dominio.periodos import TipoPeriodo, periodo_de
    from asistencia.reportes import contenido as c

    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    reporte = c.armar(
        datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, INICIO.date()), INICIO
    )
    cifrado = pdf.exportar(reporte, "admin, hoy", "Clave-De-Prueba-1")
    assert pdf.algoritmo(cifrado) == (5, 6, "/AESV3")  # AES-256, revisión 6
    for mala in ("", "otra"):
        assert PdfReader(io.BytesIO(cifrado)).decrypt(mala) == 0
    lector = PdfReader(io.BytesIO(cifrado))
    assert lector.decrypt("Clave-De-Prueba-1") != 0
    texto = " ".join(p.extract_text() for p in lector.pages)
    assert "Ceci Faltas Ficticia" in texto and "hora local de su puesto" in texto


def test_pdf_sin_cifrar_se_detecta() -> None:
    from reportlab.pdfgen import canvas

    b = io.BytesIO()
    canvas.Canvas(b).save()
    assert pdf.algoritmo(b.getvalue()) is None


# --- 2. Nada sin cifrar toca el disco ------------------------------------------------
# Vigila las aperturas para escribir desde Python (open, io.open, os.open, que es
# lo que usa tempfile). No ve escrituras hechas desde código en C; las
# librerías usadas aquí no las hacen (revisado en su código, D-144).


@pytest.mark.parametrize("formato", ["xlsx", "pdf"])
def test_no_escribe_en_disco(
    monkeypatch: pytest.MonkeyPatch,
    cliente: Client,
    datos: Datos,
    escenario: dict[str, Empleado],
    formato: str,
) -> None:
    v = _verificado(cliente, datos, escenario)
    _clave()  # la contraseña ya existe: solo se mide la exportación
    escrituras: list[str] = []
    abrir, abrir_os = builtins.open, os.open

    def vigilado(archivo: Any, modo: str = "r", *a: Any, **k: Any) -> Any:
        if any(x in modo for x in "wax+"):
            escrituras.append(str(archivo))
            raise AssertionError(f"Escribió en disco: {archivo}")
        return abrir(archivo, modo, *a, **k)

    def vigilado_os(ruta: Any, banderas: int, *a: Any, **k: Any) -> int:
        if banderas & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
            escrituras.append(str(ruta))
            raise AssertionError(f"Escribió en disco: {ruta}")
        return abrir_os(ruta, banderas, *a, **k)

    monkeypatch.setattr(builtins, "open", vigilado)
    monkeypatch.setattr(io, "open", vigilado)
    monkeypatch.setattr(os, "open", vigilado_os)
    r = _bajar(cliente, v, formato)
    monkeypatch.undo()
    assert escrituras == []
    assert r.status_code == 200 and len(r.content) > 1000


# --- 3. La contraseña ------------------------------------------------------------------


def test_contrasena_formato_unica_y_por_mes(db: None) -> None:
    dic = contrasenas.del_mes(2026, 12)
    assert FORMATO_CLAVE.match(dic)
    assert contrasenas.del_mes(2026, 12) == dic  # la misma todo el mes
    ene = contrasenas.del_mes(2027, 1)
    assert ene != dic
    assert ContrasenaMensual.objects.count() == 2
    guardada = ContrasenaMensual.objects.get(año=2026, mes=12)
    assert dic.encode() not in bytes(guardada.cifrada)  # nunca en claro en la base
    # Atada a su mes: el mismo cifrado no abre como si fuera de otro mes.
    llave = AESGCM(base64.b64decode(settings.REPORTES_LLAVE))
    with pytest.raises(Exception):  # noqa: B017
        llave.decrypt(bytes(guardada.nonce), bytes(guardada.cifrada), b"reportes:2027-01:v1")
    # No se puede cambiar ni borrar.
    from asistencia.comun.inmutable import RegistroInmutable

    with pytest.raises(RegistroInmutable):
        guardada.delete()


def test_mes_es_el_de_exportacion_en_el_centro() -> None:
    # 31 de diciembre, 11:30 p.m. en el centro = 1 de enero en UTC: sigue siendo diciembre.
    assert contrasenas.mes_de(datetime(2027, 1, 1, 5, 30, tzinfo=UTC)) == (2026, 12)
    assert contrasenas.mes_de(datetime(2027, 1, 1, 6, 0, tzinfo=UTC)) == (2027, 1)


@pytest.mark.parametrize(
    "llave", ["", "corta", "no es base64!!", base64.b64encode(b"x" * 16).decode()]
)
def test_sin_llave_valida_no_se_exporta(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado], llave: str
) -> None:
    v = _verificado(cliente, datos, escenario)
    with override_settings(REPORTES_LLAVE=llave):
        assert not contrasenas.hay_llave()
        r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/xlsx/", follow=True)
        assert "Falta configurar en el servidor la llave" in r.content.decode()
        assert r.redirect_chain and not r.has_header("Content-Disposition")
        html = cliente.get("/panel/reportes/").content.decode()
        assert "Mostrar contraseña" not in html and "REPORTES_LLAVE" in html
    assert not ContrasenaMensual.objects.exists()
    assert not Bitacora.objects.filter(accion="REPORTE_EXPORTADO").exists()


def test_llave_cambiada_no_abre_lo_guardado(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _verificado(cliente, datos, escenario)
    _clave()
    otra = base64.b64encode(b"y" * 32).decode()
    with override_settings(REPORTES_LLAVE=otra):
        r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/pdf/", follow=True)
    assert contrasenas.LLAVE_DISTINTA in r.content.decode()


def test_la_contrasena_no_se_filtra(
    caplog: pytest.LogCaptureFixture,
    cliente: Client,
    datos: Datos,
    escenario: dict[str, Empleado],
) -> None:
    v = _verificado(cliente, datos, escenario)
    caplog.set_level(logging.DEBUG)
    respuestas = [_bajar(cliente, v, "xlsx"), _bajar(cliente, v, "pdf")]
    clave = _clave()
    for r in respuestas:
        assert r.status_code == 200
        assert clave not in r["Content-Disposition"]
        assert all(clave not in str(valor) for _, valor in r.items())
        assert clave.encode() not in r.content
        assert "no-store" in r["Cache-Control"]
    assert clave not in caplog.text
    for b in Bitacora.objects.all():
        assert clave not in str(b.detalle)


def test_mostrar_contrasena(cliente: Client, jefe: User) -> None:
    assert cliente.get("/panel/reportes/contrasena/").status_code == 405
    r = cliente.post("/panel/reportes/contrasena/")
    html = r.content.decode()
    clave = _clave()
    assert r.status_code == 200 and clave in html and "diciembre de 2026" in html
    assert "no-store" in r["Cache-Control"]
    [b] = Bitacora.objects.filter(accion="REPORTE_CONTRASENA_VISTA")
    assert b.actor == jefe and b.detalle == {"mes": "2026-12"}
    html = cliente.get("/panel/bitacora/", {"tipo": "reportes"}).content.decode()
    assert "Vio la contraseña de los reportes" in html and clave not in html
    # Sin sesión, nada.
    assert Client().post("/panel/reportes/contrasena/").status_code == 404


# --- 4. Flujo y permisos -------------------------------------------------------------


def test_exportar_deja_constancia(
    cliente: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _verificado(cliente, datos, escenario)
    html = cliente.get(f"/panel/reportes/verificacion/{v.pk}/").content.decode()
    assert "Descargar Excel" in html and "Descargar PDF" in html
    assert "contraseña de <strong>diciembre de 2026</strong>" in html
    r = _bajar(cliente, v, "xlsx")
    assert r["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r["Content-Disposition"] == (
        'attachment; filename="reporte-semanal-empresa-ficticia-servicio-ficticio-ciudad-ficticia'
        '-zona-ficticia-2026-11-30.xlsx"'
    )
    assert _abrir_excel(r.content, _clave())[:2] == b"PK"
    r = _bajar(cliente, v, "pdf")
    assert r["Content-Type"] == "application/pdf"
    assert pdf.algoritmo(r.content) == (5, 6, "/AESV3")
    exportados = Bitacora.objects.filter(accion="REPORTE_EXPORTADO").order_by("creada_en")
    assert [b.detalle["formato"] for b in exportados] == ["xlsx", "pdf"]
    d = exportados[0].detalle
    assert d["contrasena_mes"] == "2026-12" and d["periodo"] == "SEMANAL"
    assert exportados[0].actor == jefe and exportados[0].objeto_id == str(v.pk)
    assert "Ficticia" not in str(d)
    html = cliente.get("/panel/bitacora/", {"tipo": "reportes"}).content.decode()
    assert "Exportó el reporte" in html and "Formato: PDF." in html


def test_solo_verificado_y_sin_cambios(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/xlsx/", follow=True)
    assert ex.NO_VERIFICADO in r.content.decode()
    v = _verificado(cliente, datos, escenario)
    datos.checar(escenario["faltas"], "ENTRADA", date(2026, 12, 2), 7)
    r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/pdf/", follow=True)
    assert ex.CAMBIO in r.content.decode()
    assert not Bitacora.objects.filter(accion="REPORTE_EXPORTADO").exists()


def test_permisos_metodos_y_formatos(
    jefe: User, cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _verificado(cliente, datos, escenario)
    url = f"/panel/reportes/verificacion/{v.pk}/exportar/"
    otro = cliente_verificado(User.objects.create_user(username="otro_exporta", is_staff=True))
    assert otro.post(url + "xlsx/").status_code == 404
    assert Client().post(url + "xlsx/").status_code == 404
    assert cliente.get(url + "xlsx/").status_code == 405
    for formato in ("csv", "xls", "XLSX", "pdf%00", "..%2F"):
        assert cliente.post(url + formato + "/").status_code == 404
    estricto = cliente_verificado(jefe)
    estricto.handler.enforce_csrf_checks = True
    assert estricto.post(url + "pdf/").status_code == 403
    assert estricto.post("/panel/reportes/contrasena/").status_code == 403
    assert not Bitacora.objects.filter(accion="REPORTE_EXPORTADO").exists()


# --- 5. Contenido -------------------------------------------------------------------


def test_formulas_y_etiquetas_no_se_ejecutan(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    datos.empleado('=HYPERLINK("http://ejemplo.invalid","x") Ficticio')
    datos.empleado("<b>Negrita</b> & <font size=40>Grande</font> Ficticia")
    v = _verificado(cliente, datos, escenario)
    plano = _abrir_excel(_bajar(cliente, v, "xlsx").content, _clave())
    with zipfile.ZipFile(io.BytesIO(plano)) as z:
        hojas = "".join(z.read(n).decode() for n in z.namelist() if "worksheets/" in n)
        estilos = z.read("xl/styles.xml").decode()
    assert "<f>" not in hojas  # ninguna celda es fórmula
    assert 'quotePrefix="1"' in estilos  # y la que empieza con "=" lleva comilla
    assert "=HYPERLINK(" in _texto_excel(plano).replace("&quot;", '"')
    lector = PdfReader(io.BytesIO(_bajar(cliente, v, "pdf").content))
    lector.decrypt(_clave())
    texto = " ".join(p.extract_text() for p in lector.pages)
    assert "<b>Negrita</b> & <font size=40>Grande</font> Ficticia" in texto


def test_reporte_anual_en_los_dos_formatos(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _verificado(cliente, datos, escenario, periodo="ANUAL")
    plano = _abrir_excel(_bajar(cliente, v, "xlsx").content, _clave())
    texto = _texto_excel(plano)
    assert "Información general de los 12 meses" in texto and "Total del año" in texto
    lector = PdfReader(io.BytesIO(_bajar(cliente, v, "pdf").content))
    lector.decrypt(_clave())
    assert "Información general de los 12 meses" in " ".join(p.extract_text() for p in lector.pages)


def test_exportar_otro_mes_usa_otra_contrasena(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _verificado(cliente, datos, escenario)
    diciembre = _bajar(cliente, v, "pdf").content
    clave_dic = _clave()
    # Mismo reporte, exportado en enero (D-143): la contraseña es la de enero.
    Reloj.ahora = datetime(2027, 1, 4, 18, 0, tzinfo=UTC)
    v_reporte = ver.reporte_de(v, Reloj.ahora)
    assert v_reporte is not None and v_reporte.huella == v.huella
    enero = _bajar(cliente, v, "pdf").content
    clave_ene = _clave()
    assert clave_ene != clave_dic
    assert PdfReader(io.BytesIO(enero)).decrypt(clave_dic) == 0
    assert PdfReader(io.BytesIO(enero)).decrypt(clave_ene) != 0
    assert PdfReader(io.BytesIO(diciembre)).decrypt(clave_dic) != 0
    assert Reloj.ahora - INICIO > timedelta(days=20)


def test_pdf_con_flujos_en_claro_no_pasa() -> None:
    from pypdf import PdfWriter
    from pypdf.generic import NameObject
    from reportlab.pdfgen import canvas

    b = io.BytesIO()
    canvas.Canvas(b).save()
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(b.getvalue())))
    w.encrypt(user_password="x", owner_password="y", algorithm="AES-256")  # noqa: S106
    entrada = w._encrypt_entry
    assert entrada is not None
    entrada[NameObject("/StmF")] = NameObject("/Identity")
    salida = io.BytesIO()
    w.write(salida)
    assert pdf.algoritmo(salida.getvalue()) == (5, 6, "")


def test_la_contrasena_no_sale_en_un_reporte_de_error(
    monkeypatch: pytest.MonkeyPatch,
    rf: Any,
    jefe: User,
    datos: Datos,
    escenario: dict[str, Empleado],
    cliente: Client,
) -> None:
    import sys

    from django.views.debug import ExceptionReporter

    v = _verificado(cliente, datos, escenario)
    clave = _clave()

    def falla(*a: Any, **k: Any) -> None:
        raise RuntimeError("falla de prueba")

    monkeypatch.setattr(OOXMLFile, "encrypt", falla)
    try:
        ex.exportar(v.pk, jefe, "xlsx", Reloj.ahora)
    except RuntimeError:
        reporte = ExceptionReporter(rf.get("/"), *sys.exc_info())
        marcos = reporte.get_traceback_data()["frames"]
        texto = reporte.get_traceback_text()
    else:
        pytest.fail("Debía fallar")
    variables = {
        (m["function"], nombre): str(valor)
        for m in marcos
        if not m["function"].startswith("test_")  # la propia prueba conoce la clave
        for nombre, valor in m["vars"]
    }
    # La variable existe en el reporte, pero oculta; y en ningún marco sale la contraseña.
    assert variables[("exportar", "contrasena")].strip("'") == "********************"
    assert [k for k, valor in variables.items() if clave in valor] == []
    assert "falla de prueba" in texto


# --- 6. Llave perdida: contraseña nueva del mes (D-145) --------------------------------

CLAVE_JEFE = "Entrada-Ficticia-2026"  # contraseña de entrada del administrador de prueba
OTRA_LLAVE = base64.b64encode(b"z" * 32).decode()
RESTABLECER = "/panel/reportes/contrasena/restablecer/"


def _con_clave(jefe: User) -> Client:
    """Le pone contraseña; cambiarla cierra sus sesiones, así que abre una nueva."""
    jefe.set_password(CLAVE_JEFE)
    jefe.save()
    return cliente_verificado(jefe)


def _pedir(cliente: Client, clave: str = CLAVE_JEFE) -> Any:
    return cliente.post(RESTABLECER, {"clave_admin": clave}, follow=True)


def test_restablecer_con_su_contrasena(
    caplog: pytest.LogCaptureFixture,
    cliente: Client,
    jefe: User,
    datos: Datos,
    escenario: dict[str, Empleado],
) -> None:
    cliente = _con_clave(jefe)
    v = _verificado(cliente, datos, escenario)
    original = _clave()
    caplog.set_level(logging.DEBUG)
    with override_settings(REPORTES_LLAVE=OTRA_LLAVE):
        # Con la llave nueva ya no se exporta y Reportes ofrece pedir otra.
        r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/exportar/pdf/", follow=True)
        assert contrasenas.LLAVE_DISTINTA in r.content.decode()
        html = cliente.get("/panel/reportes/").content.decode()
        assert "Pedir contraseña nueva" in html and "Quedan 2 de 2 reemplazos" in html
        assert "Mostrar contraseña" not in html
        assert 'autocomplete="current-password"' in html
        r = _pedir(cliente)
        html = r.content.decode()
        nueva = re.search(r'class="clave-mensual num"[^>]*>([^<]+)<', html)
        assert nueva is not None
        assert FORMATO_CLAVE.match(nueva.group(1)) and nueva.group(1) != original
        assert "reemplazo 1" in html and "no-store" in r["Cache-Control"]
        assert _clave() == nueva.group(1)
        # Ya exporta, con la nueva.
        pdf_nuevo = _bajar(cliente, v, "pdf").content
        assert PdfReader(io.BytesIO(pdf_nuevo)).decrypt(nueva.group(1)) != 0
        assert PdfReader(io.BytesIO(pdf_nuevo)).decrypt(original) == 0
        assert "Quedan 1 de 2" not in cliente.get("/panel/reportes/").content.decode()
    [b] = Bitacora.objects.filter(accion="REPORTE_CONTRASENA_RESTABLECIDA")
    assert b.actor == jefe
    assert b.detalle == {
        "mes": "2026-12",
        "reemplazo": 1,
        "permitidos": 2,
        "fuera_del_limite": False,
    }
    assert list(
        ContrasenaMensual.objects.filter(año=2026, mes=12).values_list("version", flat=True)
    ) == [1, 2]
    html = cliente.get("/panel/bitacora/", {"tipo": "reportes"}).content.decode()
    assert "Pidió una contraseña nueva" in html and "Reemplazo 1 de 2." in html
    for secreto in (CLAVE_JEFE, nueva.group(1), original):
        assert secreto not in caplog.text and secreto not in html
        assert all(secreto not in str(x.detalle) for x in Bitacora.objects.all())


def test_pasado_el_limite_se_permite_con_aviso(cliente: Client, jefe: User) -> None:
    cliente = _con_clave(jefe)
    _clave()
    llaves = [base64.b64encode(bytes([i]) * 32).decode() for i in range(1, 5)]
    for n, llave in enumerate(llaves, start=1):
        with override_settings(REPORTES_LLAVE=llave):
            html = cliente.get("/panel/reportes/").content.decode()
            if n <= 2:
                assert f"Quedan {3 - n} de 2 reemplazos" in html
            else:
                assert "Ya se usaron los 2 reemplazos de este mes" in html
                assert "fuera del límite" in html
            r = _pedir(cliente)
            assert r.status_code == 200 and "clave-mensual" in r.content.decode()
            assert ("fuera del límite del mes" in r.content.decode()) is (n > 2)
    fuera = [
        b.detalle["fuera_del_limite"]
        for b in Bitacora.objects.filter(accion="REPORTE_CONTRASENA_RESTABLECIDA").order_by(
            "creada_en"
        )
    ]
    assert fuera == [False, False, True, True]
    html = cliente.get("/panel/bitacora/", {"tipo": "reportes"}).content.decode()
    assert "Fuera del límite: reemplazo 3; se permiten 2 por mes." in html


@pytest.mark.parametrize(
    "mala", ["", "entrada-ficticia-2026", "Entrada-Ficticia-2026 ", "1234", "x" * 300]
)
def test_contrasena_de_entrada_incorrecta(cliente: Client, jefe: User, mala: str) -> None:
    cliente = _con_clave(jefe)
    _clave()
    with override_settings(REPORTES_LLAVE=OTRA_LLAVE):
        r = _pedir(cliente, mala)
    assert ex.CLAVE_INCORRECTA in r.content.decode()
    assert ContrasenaMensual.objects.count() == 1
    assert not Bitacora.objects.filter(accion="REPORTE_CONTRASENA_RESTABLECIDA").exists()


def test_limite_de_intentos(cliente: Client, jefe: User) -> None:
    cliente = _con_clave(jefe)
    _clave()
    with override_settings(REPORTES_LLAVE=OTRA_LLAVE):
        for _ in range(5):
            assert ex.CLAVE_INCORRECTA in _pedir(cliente, "mal").content.decode()
        # Bloqueado: ni con la correcta.
        assert "Demasiados intentos" in _pedir(cliente).content.decode()
    assert ContrasenaMensual.objects.count() == 1
    [b] = Bitacora.objects.filter(accion="ACCESO_BLOQUEADO")
    assert b.objeto_id == str(jefe.pk) and b.detalle == {"ambito": "admin_cambio"}


def test_no_se_reemplaza_si_no_hace_falta(cliente: Client, jefe: User) -> None:
    cliente = _con_clave(jefe)
    # Todavía no hay contraseña del mes.
    assert contrasenas.NO_HACE_FALTA in _pedir(cliente).content.decode()
    original = _clave()
    # La llave abre la guardada.
    assert contrasenas.NO_HACE_FALTA in _pedir(cliente).content.decode()
    # Sin llave configurada.
    with override_settings(REPORTES_LLAVE=""):
        assert "Falta configurar" in _pedir(cliente).content.decode()
    assert _clave() == original and ContrasenaMensual.objects.count() == 1
    assert not Bitacora.objects.filter(accion="REPORTE_CONTRASENA_RESTABLECIDA").exists()


def test_restablecer_permisos(jefe: User, cliente: Client) -> None:
    cliente = _con_clave(jefe)
    _clave()
    with override_settings(REPORTES_LLAVE=OTRA_LLAVE):
        assert cliente.get(RESTABLECER).status_code == 405
        assert Client().post(RESTABLECER, {"clave_admin": CLAVE_JEFE}).status_code == 404
        estricto = cliente_verificado(jefe)
        estricto.handler.enforce_csrf_checks = True
        assert estricto.post(RESTABLECER, {"clave_admin": CLAVE_JEFE}).status_code == 403
        # Otro administrador usa su propia contraseña, no la del jefe.
        otro_usuario = User.objects.create_user(
            username="otro_restablece",
            password="Otra-Ficticia-2026",  # noqa: S106 (ficticia)
            is_staff=True,
        )
        otro = cliente_verificado(otro_usuario)
        assert ex.CLAVE_INCORRECTA in _pedir(otro, CLAVE_JEFE).content.decode()
        assert "clave-mensual" in _pedir(otro, "Otra-Ficticia-2026").content.decode()
    [b] = Bitacora.objects.filter(accion="REPORTE_CONTRASENA_RESTABLECIDA")
    assert b.actor == otro_usuario


def test_cada_mes_empieza_con_sus_reemplazos(jefe: User, cliente: Client) -> None:
    cliente = _con_clave(jefe)
    _clave()
    for i in (7, 8):  # dos pérdidas de llave en diciembre: se gastan los 2 reemplazos
        with override_settings(REPORTES_LLAVE=base64.b64encode(bytes([i]) * 32).decode()):
            assert "clave-mensual" in _pedir(cliente).content.decode()
    with override_settings(REPORTES_LLAVE=base64.b64encode(bytes([8]) * 32).decode()):
        assert contrasenas.estado(2026, 12).fuera_del_limite
        Reloj.ahora = datetime(2027, 1, 4, 18, 0, tzinfo=UTC)
        assert contrasenas.estado(2027, 1) == contrasenas.EstadoMes(True, True, 0, 2)
        enero = _clave()
        assert FORMATO_CLAVE.match(enero)
    assert ContrasenaMensual.objects.get(año=2027, mes=1).version == 1


def test_la_clave_del_admin_no_sale_en_un_reporte_de_error(
    monkeypatch: pytest.MonkeyPatch, jefe: User
) -> None:
    import sys

    from django.views.debug import ExceptionReporter

    cliente = _con_clave(jefe)
    _clave()

    def falla(*a: Any, **k: Any) -> None:
        raise RuntimeError("la base no responde (prueba)")

    monkeypatch.setattr(contrasenas, "reemplazar", falla)
    cliente.raise_request_exception = True
    with override_settings(REPORTES_LLAVE=OTRA_LLAVE):
        try:
            cliente.post(RESTABLECER, {"clave_admin": CLAVE_JEFE})
        except RuntimeError:
            info = sys.exc_info()
        else:
            pytest.fail("Debía fallar")
    # El request real se toma del marco de la vista, como lo haría Django.
    marcos = [t.tb_frame for t in _recorrer(info[2])]
    request = next(
        f.f_locals["request"] for f in marcos if isinstance(f.f_locals.get("request"), HttpRequest)
    )
    reporte = ExceptionReporter(request, *info)
    datos = reporte.get_traceback_data()
    assert datos["filtered_POST_items"]
    assert dict(datos["filtered_POST_items"])["clave_admin"] == "********************"
    texto = reporte.get_traceback_text()
    assert CLAVE_JEFE not in texto and "la base no responde" in texto
    fugas = [
        (m["filename"].rsplit("/", 3)[-3:], m["function"], nombre)
        for m in datos["frames"]
        # Fuera quedan la prueba y el cliente de pruebas, que arman la petición
        # y no existen en el servidor de verdad.
        if not m["function"].startswith("test_") and "/django/test/" not in m["filename"]
        for nombre, valor in m["vars"]
        if CLAVE_JEFE in str(valor)
    ]
    assert fugas == []


def _recorrer(tb: Any) -> list[Any]:
    salida = []
    while tb is not None:
        salida.append(tb)
        tb = tb.tb_next
    return salida
