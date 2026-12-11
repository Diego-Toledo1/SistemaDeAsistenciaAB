"""Importar empleados desde Excel (P-022, D-147, D-150)."""

from __future__ import annotations

import io
import re
import zipfile
from datetime import date, time, timedelta
from typing import Any

import openpyxl
import pytest
import time_machine
from django.contrib.auth.models import User
from django.core.files import temp as temporales
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.files.uploadhandler import StopUpload
from django.test import Client, override_settings
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.panel import importar as vista
from asistencia.personal import empleados as emp
from asistencia.personal import importacion as imp
from asistencia.personal.models import AsignacionHorario, AsignacionPuesto, Empleado, Horario
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

IMPORTAR = "/panel/empleados/importar/"
PLANTILLA = "/panel/empleados/importar/plantilla/"
CONFIRMAR = "/panel/empleados/importar/confirmar/"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_importar", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def lugar(puesto: Puesto, empresa: Empresa, horario: Horario) -> Puesto:
    """Empresa ficticia, Zona ficticia / Ciudad ficticia / Servicio ficticio / Puesto 1
    (Cancún) y el horario Matutino de 07:00 a 15:00."""
    return puesto


def _fila(**cambios: Any) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "nombre": "Rosa Elena Martínez Luna",
        "tipo": "Guardia",
        "empresa": "Empresa ficticia",
        "zona": "Zona ficticia",
        "ciudad": "Ciudad ficticia",
        "servicio": "Servicio ficticio",
        "puesto": "Puesto 1",
        "zona_horaria": "",
        "entrada": "07:00",
        "salida": "15:00",
        "fecha_alta": emp.hoy().strftime("%d/%m/%Y"),
        "telefono": "5512345678",
        "nacimiento": "02/04/1960",
        "genero": "Mujer",
    }
    datos.update(cambios)
    return datos


def _excel(filas: list[dict[str, Any]], titulos: list[str] | None = None) -> bytes:
    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Empleados"
    hoja.append(titulos or [c.titulo for c in imp.COLUMNAS])
    for f in filas:
        hoja.append([f.get(c.clave) for c in imp.COLUMNAS])
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(cliente: Client, contenido: bytes, nombre: str = "empleados.xlsx") -> Any:
    return cliente.post(
        IMPORTAR, {"archivo": SimpleUploadedFile(nombre, contenido, content_type=vista.XLSX)}
    )


def _html(r: Any) -> str:
    assert r.status_code == 200
    return str(r.content.decode())


def _token(html: str) -> str:
    m = re.search(r'name="datos" value="([^"]+)"', html)
    assert m, "no hay botón para confirmar"
    return m.group(1)


def _sin_confirmar(html: str) -> None:
    assert 'name="datos"' not in html and "Registrar " not in html


# --- 1. Acceso y plantilla ------------------------------------------------------------


def test_solo_administradores(lugar: Puesto) -> None:
    anonimo = Client()
    for ruta in (IMPORTAR, PLANTILLA, CONFIRMAR):
        assert anonimo.get(ruta).status_code == 404
        assert anonimo.post(ruta).status_code == 404
    no_admin = cliente_verificado(User.objects.create_user(username="sin_permiso"))
    assert no_admin.get(IMPORTAR).status_code == 404
    assert _subir(no_admin, _excel([_fila()])).status_code == 404
    assert not Empleado.objects.exists()


def test_sin_csrf_se_rechaza(jefe: User, lugar: Puesto) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    assert _subir(c, _excel([_fila()])).status_code == 403
    assert c.post(CONFIRMAR, {"datos": "x"}).status_code == 403
    assert not Empleado.objects.exists()


def test_botones_en_empleados_y_alta(cliente: Client) -> None:
    for ruta in ("/panel/empleados/", "/panel/empleados/alta/"):
        assert f'href="{IMPORTAR}"' in _html(cliente.get(ruta))
    html = _html(cliente.get(IMPORTAR))
    assert f'href="{PLANTILLA}"' in html and 'enctype="multipart/form-data"' in html


def test_plantilla(cliente: Client, lugar: Puesto, empleado: Empleado) -> None:
    Empresa.objects.create(nombre="Empresa inactiva", activa=False)
    r = cliente.get(PLANTILLA)
    assert r.status_code == 200 and r["Content-Type"] == vista.XLSX
    assert "attachment" in r["Content-Disposition"] and "no-store" in r["Cache-Control"]
    libro = openpyxl.load_workbook(io.BytesIO(r.content))
    assert libro.sheetnames[0] == "Empleados"
    titulos = [str(c.value).rstrip(" *") for c in libro["Empleados"][1]]
    assert titulos == [c.titulo for c in imp.COLUMNAS]
    assert libro["Empleados"].max_row == 1  # vacía
    todo = " ".join(
        str(c.value) for h in libro.worksheets for fila in h.iter_rows() for c in fila if c.value
    )
    assert "Empresa ficticia" in todo and "Puesto 1" in todo and "Sureste (Quintana Roo)" in todo
    # Solo catálogos activos y ningún dato de personas.
    assert "Empresa inactiva" not in todo and empleado.nombre_completo not in todo


def test_plantilla_llena_se_importa(cliente: Client, lugar: Puesto) -> None:
    libro = openpyxl.load_workbook(io.BytesIO(cliente.get(PLANTILLA).content))
    hoja = libro["Empleados"]
    f = _fila()
    hoja.append([f[c.clave] for c in imp.COLUMNAS])
    salida = io.BytesIO()
    libro.save(salida)
    html = _html(_subir(cliente, salida.getvalue()))
    assert "Todo está bien" in html and "Rosa Elena Martínez Luna" in html
    _token(html)


def test_plantilla_vacia(cliente: Client, lugar: Puesto) -> None:
    html = _html(_subir(cliente, cliente.get(PLANTILLA).content))
    assert "no trae empleados" in html
    _sin_confirmar(html)


# --- 2. Análisis y registro -------------------------------------------------------------


def test_analizar_no_guarda_y_confirmar_registra(
    cliente: Client, lugar: Puesto, horario: Horario, jefe: User
) -> None:
    filas = [
        _fila(),
        _fila(nombre="Juan Pérez Gómez", tipo="limpieza", genero="hombre", entrada="", salida=""),
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert "se registrarán 2 personas" in html and "Registrar 2 personas" in html
    assert "Sin horario" in html and "No se pudo calcular" in html
    assert "Se crearán" not in html  # todo existe
    assert not Empleado.objects.exists()
    assert not Bitacora.objects.exists()
    r = cliente.post(CONFIRMAR, {"datos": _token(html)}, follow=True)
    assert "Se registraron 2 personas" in r.content.decode()
    rosa = Empleado.objects.get(nombre_completo="Rosa Elena Martínez Luna")
    juan = Empleado.objects.get(nombre_completo="Juan Pérez Gómez")
    assert (rosa.tipo, rosa.genero, rosa.telefono) == ("GUARDIA", "MUJER", "5512345678")
    assert rosa.fecha_nacimiento == date(1960, 4, 2) and rosa.fecha_alta == emp.hoy()
    assert (juan.tipo, juan.genero) == ("LIMPIEZA", "HOMBRE")
    assert rosa.puesto == lugar and rosa.empresa.nombre == "Empresa ficticia"
    assert AsignacionHorario.objects.get(empleado=rosa).horario == horario
    assert not AsignacionHorario.objects.filter(empleado=juan).exists()
    assert AsignacionPuesto.objects.filter(empleado__in=[rosa, juan]).count() == 2
    assert Bitacora.objects.filter(accion="EMPLEADO_ALTA", actor=jefe).count() == 2
    lote = Bitacora.objects.get(accion=imp.ACCION)
    assert lote.detalle == {"empleados": 2, "lugares": 0, "horarios": 0}
    assert "Rosa" not in str(lote.detalle)
    assert Horario.objects.count() == 1


def test_doble_envio_guarda_una_vez(cliente: Client, lugar: Puesto) -> None:
    token = _token(_html(_subir(cliente, _excel([_fila()]))))
    cliente.post(CONFIRMAR, {"datos": token})
    r = cliente.post(CONFIRMAR, {"datos": token}, follow=True)
    assert "ya estaba guardada" in r.content.decode()
    assert Empleado.objects.count() == 1
    assert Bitacora.objects.filter(accion=imp.ACCION).count() == 1


def test_crea_lugares_y_horarios_avisando(cliente: Client, lugar: Puesto) -> None:
    filas = [
        # Zona que ya existe escrita distinto; ciudad, servicio y puesto nuevos.
        _fila(
            ciudad="Mérida",
            servicio="Plaza Norte",
            puesto="Caseta 2",
            zona_horaria="Centro (Mérida)",
            entrada="8:00 am",
            salida="4:00 pm",
            zona="zona FICTICIA",
        ),
        # El mismo puesto nuevo, sin repetir la zona horaria; el mismo horario nuevo.
        _fila(
            nombre="Juan Pérez Gómez",
            ciudad="merida",
            servicio="Plaza norte",
            puesto="caseta 2",
            entrada="08:00",
            salida="16:00",
        ),
        # Todo nuevo, con la zona horaria por clave.
        _fila(
            nombre="Ana López Ruiz",
            zona="Zona Sur",
            ciudad="Tapachula",
            servicio="Hospital",
            puesto="Entrada",
            zona_horaria="America/Mexico_City",
        ),
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert "Se crearán porque no existen" in html
    for texto in ("Mérida", "Plaza Norte", "Caseta 2", "Zona Sur", "Tapachula", "08:00 a 16:00"):
        assert texto in html
    assert "(nuevo)" in html
    cliente.post(CONFIRMAR, {"datos": _token(html)})
    assert Empleado.objects.count() == 3
    assert Zona.objects.count() == 2 and Ciudad.objects.count() == 3
    assert Servicio.objects.count() == 3 and Puesto.objects.count() == 3
    caseta = Puesto.objects.get(nombre="Caseta 2")
    assert caseta.zona_horaria == "America/Merida"
    assert caseta.servicio.ciudad.zona == lugar.servicio.ciudad.zona
    assert set(
        Empleado.objects.filter(puesto=caseta).values_list("nombre_completo", flat=True)
    ) == {
        "Rosa Elena Martínez Luna",
        "Juan Pérez Gómez",
    }
    nuevo = Horario.objects.get(nombre="08:00 a 16:00")
    assert (nuevo.hora_entrada, nuevo.duracion_min) == (time(8), 480)
    assert AsignacionHorario.objects.filter(horario=nuevo).count() == 2
    assert Bitacora.objects.filter(accion="CATALOGO_CREADO").count() == 7
    assert Bitacora.objects.filter(accion="HORARIO_CREADO").count() == 1
    assert Bitacora.objects.get(accion=imp.ACCION).detalle == {
        "empleados": 3,
        "lugares": 7,
        "horarios": 1,
    }


def test_columnas_en_otro_orden_y_celdas_de_excel(cliente: Client, lugar: Puesto) -> None:
    """Fechas y horas como celdas de Excel, teléfono como número, columnas movidas."""
    titulos = [c.titulo for c in imp.COLUMNAS][::-1]
    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    hoja.title = "Empleados"
    hoja.append(titulos)
    f = _fila(
        fecha_alta=emp.hoy(),
        nacimiento=date(1958, 12, 31),
        entrada=time(7, 0),
        salida=time(15, 0),
        telefono=5512345678,
    )
    hoja.append([f[c.clave] for c in imp.COLUMNAS][::-1])
    salida = io.BytesIO()
    libro.save(salida)
    html = _html(_subir(cliente, salida.getvalue()))
    assert "Todo está bien" in html, html
    cliente.post(CONFIRMAR, {"datos": _token(html)})
    e = Empleado.objects.get()
    assert (e.telefono, e.fecha_nacimiento) == ("5512345678", date(1958, 12, 31))


ERRORES = [
    ({"nombre": ""}, "Nombre completo:</strong> Falta este dato."),
    ({"nombre": "José L0pez Ruiz"}, "solo con letras"),
    ({"nombre": "Rosa"}, "con apellidos"),
    # Una fórmula sin valor calculado se lee vacía: nunca se ejecuta.
    ({"nombre": '=HYPERLINK("x")'}, "Nombre completo:</strong> Falta este dato."),
    ({"tipo": "Vigilante"}, "Escribe Guardia o Limpieza."),
    ({"genero": "F"}, "Escribe Mujer, Hombre o Sin especificar."),
    ({"telefono": "55-1234-56"}, "10 dígitos"),
    ({"telefono": "55123456789"}, "10 dígitos"),
    ({"fecha_alta": "mañana"}, "Escribe la fecha como día/mes/año"),
    ({"fecha_alta": "31/02/2026"}, "Escribe la fecha como día/mes/año"),
    ({"fecha_alta": ""}, "Fecha de ingreso:</strong> Falta este dato."),
    ({"nacimiento": "1960"}, "Escribe la fecha como día/mes/año"),
    ({"nacimiento": "01/01/2100"}, "antes del ingreso"),
    ({"entrada": "siete"}, "Escribe la hora como 07:00"),
    ({"entrada": "25:00"}, "Escribe la hora como 07:00"),
    ({"salida": ""}, "Escribe las dos horas"),
    ({"entrada": "15:00", "salida": "07:00"}, "La salida debe ser después de la entrada"),
    ({"entrada": "07:00", "salida": "07:30"}, "al menos una hora"),
    ({"empresa": "Otra empresa"}, "No existe esa empresa"),
    ({"empresa": ""}, "Empresa:</strong> Falta este dato."),
    ({"zona": ""}, "Zona:</strong> Falta este dato."),
    ({"zona": "123"}, "al menos una letra"),
    ({"puesto": "Caseta nueva"}, "El puesto es nuevo: elige su zona horaria."),
    ({"puesto": "Caseta nueva", "zona_horaria": "Marte"}, "Elige una zona horaria de la lista"),
    ({"zona_horaria": "Centro (Ciudad de México)"}, "El puesto ya existe con la zona"),
]


@pytest.mark.parametrize(("cambios", "mensaje"), ERRORES)
def test_errores_por_fila(
    cliente: Client, lugar: Puesto, cambios: dict[str, str], mensaje: str
) -> None:
    html = _html(_subir(cliente, _excel([_fila(nombre="Ana López Ruiz"), _fila(**cambios)])))
    assert "1 de 2 filas tienen algo que corregir" in html
    assert mensaje in html, html[html.find("Qué corregir") :][:2000]
    assert '<span class="num">3</span>' in html  # la fila de Excel con el error
    _sin_confirmar(html)
    assert not Empleado.objects.exists() and Zona.objects.count() == 1


def test_fecha_de_ingreso_muy_adelante(cliente: Client, lugar: Puesto) -> None:
    lejos = (emp.hoy() + timedelta(days=emp.DIAS_ADELANTE_ALTA + 1)).strftime("%d/%m/%Y")
    html = _html(_subir(cliente, _excel([_fila(fecha_alta=lejos)])))
    assert "a lo más 60 días adelante" in html
    _sin_confirmar(html)


def test_nombre_repetido_en_el_archivo_y_con_activos(
    cliente: Client, lugar: Puesto, empleado: Empleado
) -> None:
    filas = [
        _fila(),
        _fila(nombre="rosa elena  MARTINEZ luna"),
        _fila(nombre=empleado.nombre_completo),
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert "El mismo nombre ya está en la fila 2." in html
    assert "Ya hay una persona activa con ese nombre completo" in html
    _sin_confirmar(html)


def test_lugares_y_horarios_inactivos(cliente: Client, lugar: Puesto, horario: Horario) -> None:
    Zona.objects.create(nombre="Zona cerrada", activa=False)
    Horario.objects.create(
        nombre="09:00 a 17:00", hora_entrada=time(9), duracion_min=480, activo=False
    )
    Empresa.objects.create(nombre="Empresa vieja", activa=False)
    filas = [
        _fila(zona="Zona cerrada"),
        _fila(nombre="Juan Pérez Gómez", entrada="09:00", salida="17:00"),
        _fila(nombre="Ana López Ruiz", empresa="empresa VIEJA"),
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert "La zona «Zona cerrada» está inactiva" in html
    assert "El horario «09:00 a 17:00» tiene esas horas y está inactivo" in html
    assert "La empresa «Empresa vieja» está inactiva." in html
    _sin_confirmar(html)


def test_horario_con_el_mismo_nombre_y_otras_horas(cliente: Client, lugar: Puesto) -> None:
    Horario.objects.create(nombre="11:00 a 19:00", hora_entrada=time(11), duracion_min=420)
    html = _html(_subir(cliente, _excel([_fila(entrada="11:00", salida="19:00")])))
    assert "El horario «11:00 a 19:00» tiene otras horas" in html
    _sin_confirmar(html)


def test_zonas_horarias_distintas_para_el_mismo_puesto_nuevo(
    cliente: Client, lugar: Puesto
) -> None:
    filas = [
        _fila(puesto="Caseta nueva", zona_horaria="Centro (Mérida)"),
        _fila(
            nombre="Juan Pérez Gómez", puesto="Caseta nueva", zona_horaria="Sureste (Quintana Roo)"
        ),
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert "La fila 2 le puso otra zona horaria a este puesto nuevo." in html
    _sin_confirmar(html)


# --- 3. Envíos raros entre el análisis y la confirmación ----------------------------------


def test_token_alterado_o_de_otro_administrador(cliente: Client, lugar: Puesto) -> None:
    token = _token(_html(_subir(cliente, _excel([_fila()]))))
    for malo in ("", "basura", token[:-2] + "xx", token + "a"):
        html = _html(cliente.post(CONFIRMAR, {"datos": malo}))
        assert "no es válido" in html
    otro = cliente_verificado(User.objects.create_user(username="otro_admin", is_staff=True))
    assert "no es válido" in _html(otro.post(CONFIRMAR, {"datos": token}))
    assert not Empleado.objects.exists()


def test_el_analisis_vence_en_una_hora(cliente: Client, lugar: Puesto) -> None:
    token = _token(_html(_subir(cliente, _excel([_fila()]))))
    with time_machine.travel(timezone.now() + timedelta(seconds=vista.VIGENCIA + 60)):
        html = _html(cliente.post(CONFIRMAR, {"datos": token}))
    assert "venció" in html
    assert not Empleado.objects.exists()


def test_si_algo_cambia_no_guarda_y_reanaliza(
    cliente: Client, lugar: Puesto, empresa: Empresa, jefe: User
) -> None:
    filas = [
        _fila(),
        _fila(
            nombre="Juan Pérez Gómez", puesto="Caseta nueva", zona_horaria="Sureste (Quintana Roo)"
        ),
    ]
    token = _token(_html(_subir(cliente, _excel(filas))))
    # Mientras tanto otro administrador crea el puesto nuevo: el plan ya no es el mismo.
    Puesto.objects.create(
        servicio=lugar.servicio, nombre="Caseta nueva", zona_horaria="America/Cancun"
    )
    html = _html(cliente.post(CONFIRMAR, {"datos": token}))
    assert "Algo cambió desde el análisis" in html and "Se crearán" not in html
    assert not Empleado.objects.exists()
    # El análisis nuevo trae su propio botón y ese sí registra.
    cliente.post(CONFIRMAR, {"datos": _token(html)})
    assert Empleado.objects.count() == 2
    # Y si alguien dio de alta a la misma persona, ya no se puede confirmar.
    token = _token(_html(_subir(cliente, _excel([_fila(nombre="Ana López Ruiz")]))))
    Empleado.objects.create(
        nombre_completo="Ana López Ruiz",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=lugar,
        fecha_alta=emp.hoy(),
    )
    html = _html(cliente.post(CONFIRMAR, {"datos": token}))
    assert "Algo cambió" in html and "Ya hay una persona activa" in html
    _sin_confirmar(html)
    assert Empleado.objects.count() == 3


def test_todo_o_nada(cliente: Client, lugar: Puesto, monkeypatch: pytest.MonkeyPatch) -> None:
    token = _token(
        _html(
            _subir(
                cliente,
                _excel(
                    [
                        _fila(puesto="Caseta nueva", zona_horaria="Centro (Mérida)"),
                        _fila(nombre="Juan Pérez Gómez"),
                    ]
                ),
            )
        )
    )
    original = emp.dar_de_alta
    llamadas = []

    def falla_la_segunda(*a: Any, **k: Any) -> Any:
        llamadas.append(1)
        if len(llamadas) == 2:
            raise emp.DatosInvalidos("Falla de prueba.", "nombre_completo")
        return original(*a, **k)

    monkeypatch.setattr(emp, "dar_de_alta", falla_la_segunda)
    html = _html(cliente.post(CONFIRMAR, {"datos": token}))
    assert "Fila 3: Falla de prueba." in html and "No se guardó nada." in html
    assert (
        not Empleado.objects.exists() and not Puesto.objects.filter(nombre="Caseta nueva").exists()
    )
    assert not Bitacora.objects.exists()


# --- 4. Archivos raros ---------------------------------------------------------------------


def test_archivos_que_no_son_excel(cliente: Client, lugar: Puesto) -> None:
    for contenido in (b"", b"Nombre,Tipo\nRosa,Guardia\n", b"PK\x03\x04no es zip", b"%PDF-1.7"):
        html = _html(_subir(cliente, contenido))
        assert "Elige el archivo" in html or "No se pudo leer el archivo" in html
        _sin_confirmar(html)
    # Un zip válido que no es Excel.
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("hola.txt", "hola")
    assert "No se pudo leer el archivo" in _html(_subir(cliente, b.getvalue()))
    assert "Elige el archivo" in _html(cliente.post(IMPORTAR, {}))


def test_bomba_zip(cliente: Client, lugar: Puesto) -> None:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/relleno.xml", b"0" * (imp._LIMITE_DESCOMPRIMIDO + 1))
    assert len(b.getvalue()) < imp.LIMITE_BYTES
    assert "demasiado grande por dentro" in _html(_subir(cliente, b.getvalue()))


def test_con_macros(cliente: Client, lugar: Puesto) -> None:
    contenido = _excel([_fila()])
    b = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(contenido)) as origen, zipfile.ZipFile(b, "w") as z:
        for parte in origen.infolist():
            z.writestr(parte, origen.read(parte))
        z.writestr("xl/vbaProject.bin", b"macro")
    assert "trae macros" in _html(_subir(cliente, b.getvalue(), "empleados.xlsm"))


def test_muy_grande_lo_corta_el_manejador(cliente: Client, lugar: Puesto) -> None:
    html = _html(_subir(cliente, b"PK\x03\x04" + b"0" * (imp.LIMITE_BYTES + 1)))
    assert "pesa más de 2 MB" in html


def test_el_tope_corta_la_subida_en_memoria() -> None:
    manejador = vista._SubidaEnMemoria()
    manejador.new_file("archivo", "a.xlsx", vista.XLSX, imp.LIMITE_BYTES)
    manejador.receive_data_chunk(b"0" * imp.LIMITE_BYTES, 0)
    with pytest.raises(StopUpload):
        manejador.receive_data_chunk(b"0", imp.LIMITE_BYTES)
    assert manejador.excedido


@override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=1)
def test_el_archivo_no_toca_el_disco(
    cliente: Client, lugar: Puesto, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Aunque Django mandaría a un archivo temporal todo lo de más de 1 byte, la
    subida se queda en memoria."""

    def prohibido(*a: Any, **k: Any) -> Any:
        raise AssertionError("se intentó escribir en disco")

    # El módulo con el que Django crea los temporales de las subidas.
    monkeypatch.setattr(temporales, "NamedTemporaryFile", prohibido)
    html = _html(_subir(cliente, _excel([_fila()])))
    assert "Todo está bien" in html


def test_columnas_que_no_son_de_la_plantilla(cliente: Client, lugar: Puesto) -> None:
    titulos = [c.titulo for c in imp.COLUMNAS]
    casos = [
        ([*titulos, "CURP"], "La columna «CURP» no es de la plantilla"),
        (titulos[:-1], "Falta la columna «Género»"),
        ([*titulos[:-1], "Tipo"], "Falta la columna «Género»"),
        ([], "La fila 1 debe tener los títulos"),
    ]
    for t, mensaje in casos:
        html = _html(_subir(cliente, _excel([_fila()], titulos=t or [None])))  # type: ignore[list-item]
        assert mensaje in html, mensaje


def test_demasiadas_filas(cliente: Client, lugar: Puesto) -> None:
    filas = [
        _fila(nombre=f"Persona Ficticia {chr(65 + i // 26)}{chr(65 + i % 26)}")
        for i in range(imp.LIMITE_FILAS + 1)
    ]
    html = _html(_subir(cliente, _excel(filas)))
    assert f"Son más de {imp.LIMITE_FILAS} empleados" in html


def test_renglones_vacios_se_ignoran(cliente: Client, lugar: Puesto) -> None:
    filas = [_fila(), {}, {}, _fila(nombre="Juan Pérez Gómez")]
    html = _html(_subir(cliente, _excel(filas)))
    assert "se registrarán 2 personas" in html
    assert '<span class="num">5</span>' in html  # número de renglón real de Excel


# --- 5. Bitácora -------------------------------------------------------------------------


def test_bitacora_describe_la_importacion(cliente: Client, lugar: Puesto) -> None:
    cliente.post(
        CONFIRMAR,
        {
            "datos": _token(
                _html(
                    _subir(
                        cliente,
                        _excel([_fila(puesto="Caseta nueva", zona_horaria="Centro (Mérida)")]),
                    )
                )
            )
        },
    )
    html = _html(cliente.get("/panel/bitacora/"))
    assert "Importó empleados desde Excel" in html
    assert "Personas: 1." in html and "Lugares nuevos: 1." in html


# --- 6. Hallazgos de la revisión independiente -------------------------------------------


def test_muy_grande_ni_se_lee(
    cliente: Client, lugar: Puesto, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con un cuerpo mayor al tope no se lee ni un byte del archivo."""

    def prohibido(*a: Any, **k: Any) -> None:
        raise AssertionError("se leyó el archivo")

    monkeypatch.setattr(vista._SubidaEnMemoria, "receive_data_chunk", prohibido)
    html = _html(_subir(cliente, b"PK\x03\x04" + b"0" * (imp.LIMITE_BYTES + 100 * 1024)))
    assert "pesa más de 2 MB" in html


def test_con_csrf_si_analiza_y_registra(jefe: User, lugar: Puesto) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', _html(c.get(IMPORTAR)))
    assert m
    archivo = SimpleUploadedFile("e.xlsx", _excel([_fila()]), content_type=vista.XLSX)
    html = _html(c.post(IMPORTAR, {"archivo": archivo, "csrfmiddlewaretoken": m.group(1)}))
    assert "Todo está bien" in html
    c.post(CONFIRMAR, {"datos": _token(html), "csrfmiddlewaretoken": m.group(1)})
    assert Empleado.objects.count() == 1


def test_medida_falsa_de_la_hoja_no_esconde_filas(cliente: Client, lugar: Puesto) -> None:
    """Un archivo que dice tener 2 renglones pero trae 3 personas: se leen las 3."""
    filas = [_fila(), _fila(nombre="Juan Pérez Gómez"), _fila(nombre="Ana López Ruiz")]
    original = _excel(filas)
    b = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as origen, zipfile.ZipFile(b, "w") as z:
        for parte in origen.infolist():
            datos = origen.read(parte)
            if parte.filename == "xl/worksheets/sheet1.xml":
                datos = re.sub(rb'<dimension ref="[^"]+"', b'<dimension ref="A1:C2"', datos)
                assert b'<dimension ref="A1:C2"' in datos
            z.writestr(parte, datos)
    html = _html(_subir(cliente, b.getvalue()))
    assert "se registrarán 3 personas" in html


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"nacimiento": 1960}, "Escribe la fecha como día/mes/año"),
        ({"fecha_alta": 46000}, "Escribe la fecha como día/mes/año"),
        ({"fecha_alta": "\u0661\u0665/\u0660\u0661/\u0662\u0660\u0662\u0666"}, "Escribe la fecha"),
        ({"entrada": "\u0667:00"}, "Escribe la hora como 07:00"),
    ],
)
def test_numeros_que_no_son_fechas_ni_horas(
    cliente: Client, lugar: Puesto, cambios: dict[str, Any], mensaje: str
) -> None:
    html = _html(_subir(cliente, _excel([_fila(**cambios)])))
    assert mensaje in html
    _sin_confirmar(html)


def test_horario_inactivo_con_las_mismas_horas(cliente: Client, lugar: Puesto) -> None:
    Horario.objects.create(
        nombre="Nocturno viejo", hora_entrada=time(10), duracion_min=480, activo=False
    )
    html = _html(_subir(cliente, _excel([_fila(entrada="10:00", salida="18:00")])))
    assert "El horario «Nocturno viejo» tiene esas horas y está inactivo" in html
    _sin_confirmar(html)
    assert Horario.objects.count() == 2


def test_el_analisis_muestra_telefono_y_nacimiento(cliente: Client, lugar: Puesto) -> None:
    html = _html(
        _subir(
            cliente, _excel([_fila(), _fila(nombre="Juan Pérez Gómez", telefono="", nacimiento="")])
        )
    )
    assert "5512345678" in html and "02/04/1960" in html and "Sin dato" in html


def test_sin_defusedxml_no_lee(lugar: Puesto, monkeypatch: pytest.MonkeyPatch) -> None:
    import openpyxl.xml

    assert openpyxl.xml.DEFUSEDXML is True  # instalado y en uso
    monkeypatch.setattr(openpyxl.xml, "DEFUSEDXML", False)
    with pytest.raises(RuntimeError, match="defusedxml"):
        imp.leer(_excel([_fila()]))
