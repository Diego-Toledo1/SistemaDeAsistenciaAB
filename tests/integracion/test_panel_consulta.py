"""Panel, parte 4: Inicio, Empleados, panel del empleado y Asistencia (solo lectura)."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos.models import Dispositivo
from asistencia.panel import views
from asistencia.personal.models import AsignacionHorario, Empleado, Horario
from asistencia.personal.servicios import registrar_vacaciones
from asistencia.registros.models import Checada
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
LUNES = date(2026, 11, 23)
MIERCOLES = date(2026, 11, 25)
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún (3 p.m. en el centro).
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)


class _Reloj:
    @staticmethod
    def now() -> datetime:
        return AHORA


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, "timezone", _Reloj)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_consulta", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


class Datos:
    def __init__(self, dispositivo: Dispositivo, puesto: Puesto, empresa: Empresa) -> None:
        self.dispositivo, self.puesto, self.empresa = dispositivo, puesto, empresa
        self.horario = Horario.objects.create(
            nombre="Siete", hora_entrada=time(7), duracion_min=480
        )

    def empleado(
        self,
        nombre: str,
        *,
        horario: bool = True,
        puesto: Puesto | None = None,
        empresa: Empresa | None = None,
        tipo: str = "GUARDIA",
    ) -> Empleado:
        e = Empleado.objects.create(
            nombre_completo=nombre,
            tipo=tipo,
            empresa=empresa or self.empresa,
            puesto=puesto or self.puesto,
            fecha_alta=date(2026, 1, 1),
            telefono="5512345678",
        )
        if horario:
            AsignacionHorario.objects.create(
                empleado=e, horario=self.horario, vigente_desde=date(2026, 1, 1)
            )
        return e

    def checar(self, e: Empleado, tipo: str, fecha: date, h: int, m: int = 0) -> None:
        zona = ZoneInfo(e.puesto.zona_horaria)
        Checada.objects.create(
            empleado=e,
            dispositivo=self.dispositivo,
            puesto=e.puesto,
            fuera_de_puesto=False,
            zona_horaria=str(zona),
            tipo=tipo,
            registrada_en=datetime.combine(fecha, time(h, m), tzinfo=zona),
            fecha_local=fecha,
            id_solicitud=uuid.uuid4(),
        )

    def jornada(self, e: Empleado, fecha: date, entrada: int = 0, salida: bool = True) -> None:
        self.checar(e, "ENTRADA", fecha, 7, entrada)
        self.checar(e, "SALIDA_COMIDA", fecha, 12)
        self.checar(e, "REGRESO_COMIDA", fecha, 13)
        if salida:
            self.checar(e, "SALIDA", fecha, 15)


@pytest.fixture
def datos(dispositivo: Dispositivo, puesto: Puesto, empresa: Empresa) -> Datos:
    return Datos(dispositivo, puesto, empresa)


@pytest.fixture
def escenario(datos: Datos, jefe: User) -> dict[str, Empleado]:
    """Lunes 23 cerrado y miércoles 25 en curso, con un caso de cada estado."""
    tarde = datos.empleado("Ángela Tarde Ficticia")
    datos.jornada(tarde, LUNES, entrada=20)
    datos.checar(tarde, "ENTRADA", MIERCOLES, 7, 5)
    falta = datos.empleado("Bruno Falta Ficticio")
    vacaciones = datos.empleado("Carla Vacaciones Ficticia")
    registrar_vacaciones(vacaciones.pk, LUNES, MIERCOLES, jefe)
    sin_horario = datos.empleado("Dario Sinhorario Ficticio", horario=False)
    abierta = datos.empleado("Elena Abierta Ficticia")
    datos.jornada(abierta, LUNES, salida=False)
    datos.jornada(abierta, MIERCOLES)
    return {
        "tarde": tarde,
        "falta": falta,
        "vacaciones": vacaciones,
        "sin_horario": sin_horario,
        "abierta": abierta,
    }


def _filas(html: str) -> list[str]:
    cuerpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0] if "<tbody>" in html else ""
    return [f for f in cuerpo.split("<tr>")[1:]]


def _fila_de(html: str, nombre: str) -> str:
    return next(f for f in _filas(html) if nombre in f)


# Acceso


@pytest.mark.parametrize("ruta", ["/panel/empleados/", "/panel/asistencia/", "/panel/empleados/1/"])
def test_las_pantallas_nuevas_exigen_administrador(jefe: User, ruta: str) -> None:
    assert Client().get(ruta).status_code == 404
    parcial = Client()
    parcial.force_login(jefe)
    assert parcial.get(ruta).status_code == 302


@pytest.mark.parametrize("ruta", ["/panel/empleados/", "/panel/asistencia/"])
def test_solo_lectura(cliente: Client, ruta: str) -> None:
    assert cliente.post(ruta).status_code == 405


def test_empleado_inexistente_es_404(cliente: Client) -> None:
    assert cliente.get("/panel/empleados/999999/").status_code == 404


# Asistencia de un día cerrado


def test_asistencia_de_un_dia_cerrado(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get("/panel/asistencia/", {"fecha": "2026-11-23"}).content.decode()
    assert "Lunes 23 de noviembre" in html
    tarde = _fila_de(html, "Ángela Tarde")
    assert "Terminó" in tarde and "Retardo" in tarde and "7:20 a.m." in tarde
    assert "12:00 p.m. a 1:00 p.m." in tarde and "3:00 p.m." in tarde
    assert "Falta" in _fila_de(html, "Bruno Falta")
    assert "Vacaciones" in _fila_de(html, "Carla Vacaciones")
    sin = _fila_de(html, "Dario Sinhorario")
    assert "No se pudo calcular" in sin and "Sin horario asignado" in sin
    assert "Salida faltante" in _fila_de(html, "Elena Abierta")


@pytest.mark.parametrize(
    ("filtro", "esperados"),
    [
        ({"estado": "FALTA"}, ["Bruno Falta"]),
        ({"estado": "ERROR"}, ["Dario Sinhorario"]),
        ({"estado": "SALIDA_FALTANTE"}, ["Elena Abierta"]),
        ({"incidencia": "RETARDO"}, ["Ángela Tarde"]),
        ({"nombre": "angela"}, ["Ángela Tarde"]),
        ({"nombre": "ficticia carla"}, ["Carla Vacaciones"]),
    ],
)
def test_filtros_de_asistencia(
    cliente: Client, escenario: dict[str, Empleado], filtro: dict[str, str], esperados: list[str]
) -> None:
    html = cliente.get("/panel/asistencia/", {"fecha": "2026-11-23", **filtro}).content.decode()
    filas = _filas(html)
    assert len(filas) == len(esperados)
    for nombre in esperados:
        assert any(nombre in f for f in filas)


def test_asistencia_de_hoy_en_la_zona_de_cada_puesto(
    cliente: Client, escenario: dict[str, Empleado]
) -> None:
    html = cliente.get("/panel/asistencia/").content.decode()
    assert "<p>Hoy." in html
    assert "Presente" in _fila_de(html, "Ángela Tarde")
    # 4 p.m. en Cancún: ya pasó su hora, pero el día no ha cerrado.
    bruno = _fila_de(html, "Bruno Falta")
    assert "Sin entrada" in bruno and "Falta" not in bruno.replace("Bruno Falta", "")
    assert "Terminó" in _fila_de(html, "Elena Abierta")


@pytest.mark.parametrize(
    ("valor", "aviso"),
    [
        ("2026-11-26", "todavía no llega"),
        ("2026-13-45", "no es válida"),
        ("ayer", "no es válida"),
        ("1999-01-01", "demasiado antigua"),
    ],
)
def test_fecha_no_valida_muestra_hoy_con_aviso(
    cliente: Client, escenario: dict[str, Empleado], valor: str, aviso: str
) -> None:
    r = cliente.get("/panel/asistencia/", {"fecha": valor})
    assert r.status_code == 200
    html = r.content.decode()
    assert aviso in html and "<p>Hoy." in html


@pytest.mark.parametrize(
    "consulta",
    [
        {"estado": "<script>"},
        {"incidencia": "DROP TABLE"},
        {"empresa": "abc"},
        {"zona": "-1"},
        {"ciudad": "99999999999999"},
        {"servicio": "1 OR 1=1"},
        {"tipo": "JEFE"},
        {"p": "abc"},
        {"p": "999"},
    ],
)
def test_parametros_raros_se_ignoran(
    cliente: Client, escenario: dict[str, Empleado], consulta: dict[str, str]
) -> None:
    for ruta in ("/panel/asistencia/", "/panel/empleados/"):
        r = cliente.get(ruta, consulta)
        assert r.status_code == 200
        assert "<script>" not in r.content.decode()
        assert len(_filas(r.content.decode())) == 5


def test_comparacion_con_la_semana_anterior(
    cliente: Client, escenario: dict[str, Empleado], datos: Datos
) -> None:
    html = cliente.get("/panel/asistencia/", {"fecha": "2026-11-23"}).content.decode()
    comp = html.split("Comparación con el mismo día", 1)[1]
    # Lunes 23: llegaron 2 de 3 que debían (falta Bruno; vacaciones y sin horario no cuentan).
    assert "66.7%" in comp
    # Lunes 16: nadie checó.
    assert "16 nov" in comp and "0%" in comp


# Empleados


def test_lista_de_empleados_con_su_estado_de_hoy(
    cliente: Client, escenario: dict[str, Empleado]
) -> None:
    html = cliente.get("/panel/empleados/").content.decode()
    assert len(_filas(html)) == 5
    tarde = _fila_de(html, "Ángela Tarde")
    assert "7:00 a.m. a 3:00 p.m." in tarde and "Presente" in tarde
    assert "Sin horario" in _fila_de(html, "Dario Sinhorario")
    assert f'href="/panel/empleados/{escenario["tarde"].pk}/"' in tarde


def test_filtros_de_empleados_por_lugar_y_tipo(
    cliente: Client, datos: Datos, empresa: Empresa
) -> None:
    otra_zona = Zona.objects.create(nombre="Zona dos")
    otra_ciudad = Ciudad.objects.create(zona=otra_zona, nombre="Ciudad dos")
    otro_servicio = Servicio.objects.create(ciudad=otra_ciudad, nombre="Servicio dos")
    otro_puesto = Puesto.objects.create(
        servicio=otro_servicio, nombre="Puesto dos", zona_horaria="America/Mexico_City"
    )
    otra_empresa = Empresa.objects.create(nombre="Otra empresa")
    datos.empleado("Uno Aqui Ficticio")
    datos.empleado("Dos Alla Ficticio", puesto=otro_puesto, empresa=otra_empresa, tipo="LIMPIEZA")
    casos: list[tuple[dict[str, str | int], str]] = [
        ({"zona": otra_zona.pk}, "Dos Alla"),
        ({"ciudad": otra_ciudad.pk}, "Dos Alla"),
        ({"servicio": otro_servicio.pk}, "Dos Alla"),
        ({"tipo": "LIMPIEZA"}, "Dos Alla"),
        ({"tipo": "GUARDIA"}, "Uno Aqui"),
    ]
    for filtro, nombre in casos:
        filas = _filas(cliente.get("/panel/empleados/", filtro).content.decode())
        assert len(filas) == 1 and nombre in filas[0], filtro
    # La empresa la pone el selector de arriba (D-161); en la dirección no cuenta.
    filas = _filas(cliente.get("/panel/empleados/", {"empresa": otra_empresa.pk}).content.decode())
    assert len(filas) == 2
    for elegida, nombre in ((otra_empresa, "Dos Alla"), (empresa, "Uno Aqui")):
        cliente.post("/panel/empresa/", {"empresa": elegida.pk})
        filas = _filas(cliente.get("/panel/empleados/").content.decode())
        assert len(filas) == 1 and nombre in filas[0], elegida.nombre


def test_paginacion_conserva_los_filtros(cliente: Client, datos: Datos) -> None:
    for i in range(30):
        datos.empleado(f"Persona {i:02d} Ficticia")
    primera = cliente.get("/panel/empleados/", {"nombre": "ficticia"}).content.decode()
    assert len(_filas(primera)) == views.POR_PAGINA
    assert "1 a 25 de 30" in primera
    assert 'href="?nombre=ficticia&amp;p=2"' in primera
    segunda = cliente.get("/panel/empleados/", {"nombre": "ficticia", "p": "2"}).content.decode()
    assert len(_filas(segunda)) == 5 and "26 a 30 de 30" in segunda


def test_lista_vacia(cliente: Client) -> None:
    html = cliente.get("/panel/empleados/").content.decode()
    assert "Todavía no hay empleados registrados" in html
    html = cliente.get("/panel/empleados/", {"nombre": "nadie"}).content.decode()
    assert "Ningún empleado coincide" in html and "Quitar filtros" in html


def test_nombres_se_escapan(cliente: Client, datos: Datos) -> None:
    e = datos.empleado('<img src=x onerror="alert(1)"> Ficticio')
    for ruta in ("/panel/empleados/", f"/panel/empleados/{e.pk}/", "/panel/asistencia/"):
        html = cliente.get(ruta).content.decode()
        assert "<img src=x" not in html
        assert "&lt;img src=x" in html


# Panel del empleado


def test_panel_del_empleado(cliente: Client, escenario: dict[str, Empleado], datos: Datos) -> None:
    e = escenario["tarde"]
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-11"}).content.decode()
    assert "<h1>Ángela Tarde Ficticia</h1>" in html
    assert "551 234 5678" in html and "7:00 a.m. a 3:00 p.m." in html
    assert "Resumen de noviembre de 2026" in html
    # El lunes 23 checó con retardo; los demás días laborales de noviembre, falta.
    assert "Lunes 23 de noviembre: Retardo" in html
    assert "Martes 24 de noviembre: Falta" in html
    assert "Domingo 22 de noviembre: Descanso" in html
    assert "Miércoles 25 de noviembre: Presente" in html
    # Los días que aún no llegan quedan en blanco.
    assert 'title="Jueves 26 de noviembre"' in html
    assert "Mes siguiente" not in html and "Mes anterior" in html


def test_panel_del_empleado_con_vacaciones(cliente: Client, escenario: dict[str, Empleado]) -> None:
    e = escenario["vacaciones"]
    html = cliente.get(f"/panel/empleados/{e.pk}/").content.decode()
    assert "Del 23 nov al 25 nov" in html
    assert "Lunes 23 de noviembre: Vacaciones" in html


@pytest.mark.parametrize("mes", ["2026-12", "2027-01", "abc", "2026-13", "1999-05", ""])
def test_mes_no_valido_o_futuro_muestra_el_actual(
    cliente: Client, escenario: dict[str, Empleado], mes: str
) -> None:
    e = escenario["tarde"]
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": mes}).content.decode()
    assert "Resumen de noviembre de 2026" in html


def test_mes_anterior(cliente: Client, escenario: dict[str, Empleado]) -> None:
    e = escenario["tarde"]
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-10"}).content.decode()
    assert "Resumen de octubre de 2026" in html
    assert "?mes=2026-11" in html and "?mes=2026-09" in html


# Inicio


def test_inicio_cuenta_el_personal_de_hoy(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get("/panel/").content.decode()
    assert "5 con día de trabajo hoy" in html
    momento = html.split("Personal en este momento", 1)[1].split("Atención inmediata", 1)[0]
    for estado, n in [
        ("Presente", 1),
        ("Terminó", 1),
        ("Sin entrada", 1),
        ("Vacaciones", 1),
        ("No se pudo calcular", 1),
    ]:
        assert re.search(rf"{estado}</span>\s*<b>{n}</b>", momento), estado
    atencion = html.split("Atención inmediata", 1)[1]
    assert "/panel/asistencia/?estado=SIN_ENTRADA" in atencion
    assert "/panel/asistencia/?estado=ERROR" in atencion
    # Martes 24: último día laboral; Elena no está abierta ese día, nadie más checó.
    assert "Martes 24 de noviembre" in atencion


def test_inicio_graficas_de_faltas(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get("/panel/").content.decode()
    faltas = html.split("Faltas por día", 1)[1].split("Retardos por día", 1)[0]
    # Lunes 23: falta solo Bruno. Martes 24: faltan Ángela, Bruno y Elena.
    assert "Lunes 23 de noviembre: 1 faltas" in faltas
    assert "Martes 24 de noviembre: 3 faltas" in faltas
    assert "/panel/asistencia/?fecha=2026-11-24&amp;estado=FALTA" in faltas
    # Domingo: no es laboral, no aparece.
    assert "Domingo 22" not in faltas


def test_inicio_sin_datos(cliente: Client) -> None:
    r = cliente.get("/panel/")
    assert r.status_code == 200
    html = r.content.decode()
    assert "No hay personal con día de trabajo hoy" in html
    assert "Nadie debía llegar todavía" in html


# Calidad


@pytest.mark.parametrize("ruta", ["/panel/", "/panel/empleados/", "/panel/asistencia/"])
def test_consultas_fijas_sin_importar_cuantos_empleados(
    cliente: Client, datos: Datos, ruta: str
) -> None:
    def contar() -> int:
        with CaptureQueriesContext(connection) as c:
            assert cliente.get(ruta).status_code == 200
        return len(c)

    for i in range(3):
        datos.jornada(datos.empleado(f"Primero {i} Ficticio"), LUNES)
    pocas = contar()
    for i in range(12):
        datos.jornada(datos.empleado(f"Segundo {i} Ficticio"), LUNES)
    assert contar() == pocas


def test_sin_codigo_incrustado_con_datos(cliente: Client, escenario: dict[str, Empleado]) -> None:
    e = escenario["tarde"]
    for ruta in (
        "/panel/",
        "/panel/empleados/",
        "/panel/asistencia/?fecha=2026-11-23",
        f"/panel/empleados/{e.pk}/",
    ):
        html = cliente.get(ruta).content.decode()
        assert " style=" not in html and "<style" not in html, ruta
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), ruta
        assert not re.search(r"\son[a-z]+=", html), ruta
        # Números de las gráficas con punto decimal (no con coma de la configuración regional).
        assert not re.search(r'(?:x|y|width|height)="\d+,\d+%"', html), ruta


def test_sin_entrada_dice_sin_registro(cliente: Client, escenario: dict[str, Empleado]) -> None:
    bruno = _fila_de(cliente.get("/panel/asistencia/").content.decode(), "Bruno Falta")
    entrada = bruno.split('data-t="Entrada"', 1)[1].split("</td>", 1)[0]
    assert "Sin registro" in entrada


# Revisión independiente (2026-12-03): zona horaria cerca de la medianoche (M1)


def _reloj_en(monkeypatch: pytest.MonkeyPatch, instante: datetime) -> None:
    class Reloj:
        @staticmethod
        def now() -> datetime:
            return instante

    monkeypatch.setattr(views, "timezone", Reloj)


# 23:30 del miércoles 25 en el centro = 00:30 del jueves 26 en Cancún.
MEDIANOCHE_CANCUN = datetime(2026, 11, 26, 5, 30, tzinfo=UTC)
# 1:00 del jueves 26 en el centro = 11 p.m. del miércoles 25 en Tijuana.
MEDIANOCHE_TIJUANA = datetime(2026, 11, 26, 7, 0, tzinfo=UTC)


def _puesto_en(zona: str, base: Puesto) -> Puesto:
    return Puesto.objects.create(servicio=base.servicio, nombre=f"Puesto {zona}", zona_horaria=zona)


def test_fecha_pedida_se_muestra_aunque_sea_hoy_en_el_centro(
    cliente: Client, escenario: dict[str, Empleado], monkeypatch: pytest.MonkeyPatch
) -> None:
    _reloj_en(monkeypatch, MEDIANOCHE_CANCUN)
    html = cliente.get("/panel/asistencia/", {"fecha": "2026-11-25"}).content.decode()
    assert "Miércoles 25 de noviembre" in html and "<p>Hoy." not in html
    # En Cancún el miércoles ya cerró: Bruno tiene falta, no "Por llegar" del jueves.
    assert "Falta" in _fila_de(html, "Bruno Falta").replace("Bruno Falta", "")
    assert 'max="2026-11-26"' in html


def test_fecha_que_ya_llego_en_algun_puesto_se_acepta(
    cliente: Client, escenario: dict[str, Empleado], monkeypatch: pytest.MonkeyPatch
) -> None:
    _reloj_en(monkeypatch, MEDIANOCHE_CANCUN)
    html = cliente.get("/panel/asistencia/", {"fecha": "2026-11-26"}).content.decode()
    assert "todavía no llega" not in html
    assert "Jueves 26 de noviembre" in html


def test_inicio_no_grafica_un_dia_que_sigue_abierto_en_algun_puesto(
    cliente: Client, datos: Datos, puesto: Puesto, monkeypatch: pytest.MonkeyPatch
) -> None:
    datos.empleado("Tomas Tijuana Ficticio", puesto=_puesto_en("America/Tijuana", puesto))
    _reloj_en(monkeypatch, MEDIANOCHE_TIJUANA)
    html = cliente.get("/panel/").content.decode()
    faltas = html.split("Faltas por día", 1)[1].split("Retardos por día", 1)[0]
    assert "Miércoles 25 de noviembre" not in faltas
    assert "Martes 24 de noviembre: 1 faltas" in faltas


def test_inicio_grafica_el_dia_que_ya_cerro_en_todos_los_puestos(
    cliente: Client, escenario: dict[str, Empleado], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Todo el escenario está en Cancún, donde el miércoles ya cerró.
    _reloj_en(monkeypatch, MEDIANOCHE_CANCUN)
    html = cliente.get("/panel/").content.decode()
    faltas = html.split("Faltas por día", 1)[1].split("Retardos por día", 1)[0]
    assert "Miércoles 25 de noviembre: 1 faltas" in faltas


@pytest.mark.parametrize("ruta", ["/panel/", "/panel/asistencia/", "empleado"])
def test_nota_de_zona_horaria_en_las_consultas(
    cliente: Client, escenario: dict[str, Empleado], ruta: str
) -> None:
    if ruta == "empleado":
        ruta = f"/panel/empleados/{escenario['tarde'].pk}/"
    html = cliente.get(ruta).content.decode()
    assert "cierra a la medianoche de su puesto" in html


# Horario del día en el historial del empleado (B1)


def test_historial_dibuja_el_horario_vigente_de_cada_dia(cliente: Client, datos: Datos) -> None:
    e = datos.empleado("Hugo Horario Ficticio")
    tarde = Horario.objects.create(nombre="Catorce", hora_entrada=time(14), duracion_min=480)
    AsignacionHorario.objects.create(empleado=e, horario=tarde, vigente_desde=date(2026, 11, 16))
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-11"}).content.decode()
    martes_10 = _fila_de(html, "Martes 10 de noviembre")
    assert 'class="t-plan" x="15.79%"' in martes_10
    martes_24 = _fila_de(html, "Martes 24 de noviembre")
    assert 'class="t-plan" x="52.63%"' in martes_24


# Calendario del empleado (B2)


def test_calendario_muestra_anomalias_en_descanso_y_fuera_del_periodo(
    cliente: Client, datos: Datos
) -> None:
    e = datos.empleado("Irene Anomalia Ficticia")
    e.fecha_alta = date(2026, 11, 10)
    e.save()
    datos.checar(e, "SALIDA", date(2026, 11, 22), 15)  # domingo, solo salida
    datos.checar(e, "ENTRADA", date(2026, 11, 5), 7)  # antes del alta
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-11"}).content.decode()
    assert "Domingo 22 de noviembre: Secuencia incompleta" in html
    assert "Jueves 5 de noviembre: Checada fuera de su periodo" in html


def test_calendario_sin_calcular_no_usa_el_color_de_falta(
    cliente: Client, escenario: dict[str, Empleado]
) -> None:
    e = escenario["sin_horario"]
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-11"}).content.decode()
    celda = html.split('title="Lunes 23 de noviembre: Sin calcular"', 1)[0].rsplit("<div", 1)[1]
    assert "c-error" in celda and "c-sin" not in celda


# Enlaces del Inicio (B3)


def test_inicio_retardos_y_porcentaje_llevan_a_asistencia(
    cliente: Client, escenario: dict[str, Empleado]
) -> None:
    html = cliente.get("/panel/").content.decode()
    datos_ = html.split('<dl class="datos">', 1)[1].split("</dl>", 1)[0]
    assert 'href="/panel/asistencia/?incidencia=RETARDO"' in datos_
    assert 'href="/panel/asistencia/"' in datos_


# Escrituras anónimas (B4)


@pytest.mark.parametrize(
    "ruta", ["/panel/", "/panel/empleados/", "/panel/asistencia/", "/panel/empleados/1/"]
)
def test_post_anonimo_responde_404(ruta: str) -> None:
    assert Client().post(ruta).status_code == 404


def test_post_anonimo_con_csrf_responde_403() -> None:
    # Riesgo aceptado (D-093): con CSRF activo, como en producción, el middleware
    # responde 403 antes de la vista. No revela la ruta del admin (D-089).
    assert Client(enforce_csrf_checks=True).post("/panel/").status_code == 403


def test_calendario_conserva_las_vacaciones_si_checo(
    cliente: Client, escenario: dict[str, Empleado], datos: Datos
) -> None:
    e = escenario["vacaciones"]
    datos.checar(e, "ENTRADA", LUNES, 7)
    html = cliente.get(f"/panel/empleados/{e.pk}/", {"mes": "2026-11"}).content.decode()
    assert "Lunes 23 de noviembre: Vacaciones, checó en vacaciones" in html
