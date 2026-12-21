"""Resúmenes visuales de la semana y del mes (P-008, D-146, D-153)."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dominio.periodos import Periodo, TipoPeriodo
from asistencia.panel import resumenes, views
from asistencia.personal.models import Empleado
from tests.integracion.test_panel_consulta import Datos
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

RUTA = "/panel/resumenes/"
# Miércoles 25 de noviembre de 2026, 4 p.m. en Cancún: cerraron el lunes 23 y el martes 24.
AHORA = datetime(2026, 11, 25, 21, 0, tzinfo=UTC)
LUNES, MARTES = date(2026, 11, 23), date(2026, 11, 24)
LUNES_ANTES, MARTES_ANTES = date(2026, 11, 16), date(2026, 11, 17)


def _reloj(monkeypatch: pytest.MonkeyPatch, instante: datetime) -> None:
    class Reloj:
        @staticmethod
        def now() -> datetime:
            return instante

    monkeypatch.setattr(views, "timezone", Reloj)
    monkeypatch.setattr(resumenes, "timezone", Reloj)


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    _reloj(monkeypatch, AHORA)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_resumenes", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def datos(dispositivo: object, puesto: Puesto, empresa: Empresa) -> Datos:
    return Datos(dispositivo, puesto, empresa)  # type: ignore[arg-type]


@pytest.fixture
def escenario(datos: Datos) -> dict[str, Empleado]:
    """Esta semana: Ángela va los dos días (un retardo) y Bruno falta los dos.
    La semana anterior, en los mismos días: Ángela va los dos y Bruno solo el lunes."""
    angela = datos.empleado("Ángela Resumen Ficticia")
    bruno = datos.empleado("Bruno Resumen Ficticio")
    datos.jornada(angela, LUNES, entrada=20)
    datos.jornada(angela, MARTES)
    for f in (LUNES_ANTES, MARTES_ANTES):
        datos.jornada(angela, f)
    datos.jornada(bruno, LUNES_ANTES)
    return {"angela": angela, "bruno": bruno}


def _dato(html: str, texto: str) -> tuple[str, str]:
    """Valor y comparación de un número del resumen."""
    m = re.search(
        rf"<dt>{texto}</dt><dd class=\"num\">([^<]*)<span class=\"sub\">([^<]*)</span>", html
    )
    assert m, texto
    return m.group(1), m.group(2)


# Fechas (sin base de datos)


def test_mismos_dias_antes_en_el_mes_y_la_semana() -> None:
    marzo = Periodo(TipoPeriodo.MENSUAL, date(2026, 3, 1), date(2026, 3, 31))
    assert resumenes.mismos_dias_antes(marzo) == Periodo(
        TipoPeriodo.MENSUAL, date(2026, 2, 1), date(2026, 2, 28)
    )
    parte = Periodo(TipoPeriodo.MENSUAL, date(2026, 12, 1), date(2026, 12, 13))
    assert resumenes.mismos_dias_antes(parte).hasta == date(2026, 11, 13)
    semana = Periodo(TipoPeriodo.SEMANAL, LUNES, MARTES)
    assert resumenes.mismos_dias_antes(semana) == Periodo(
        TipoPeriodo.SEMANAL, LUNES_ANTES, MARTES_ANTES
    )
    enero = Periodo(TipoPeriodo.MENSUAL, date(2027, 1, 1), date(2027, 1, 5))
    assert resumenes.mismos_dias_antes(enero).desde == date(2026, 12, 1)


@pytest.mark.parametrize(
    ("datos_get", "vista", "desde", "aviso"),
    [
        ({}, "semana", LUNES, False),
        ({"vista": "mes"}, "mes", date(2026, 11, 1), False),
        ({"vista": "año"}, "semana", LUNES, False),
        ({"vista": "semana", "fecha": "2026-11-18"}, "semana", LUNES_ANTES, False),
        ({"fecha": "abc"}, "semana", LUNES, True),
        ({"fecha": "2026-13-40"}, "semana", LUNES, True),
        ({"fecha": "2027-01-01"}, "semana", LUNES, True),
        ({"fecha": "2019-12-31"}, "semana", LUNES, True),
        ({"vista": "5", "fecha": "12345678"}, "semana", LUNES, True),
    ],
)
def test_leer_pedido(datos_get: dict[str, str], vista: str, desde: date, aviso: bool) -> None:
    pedido = resumenes.leer_pedido(datos_get, date(2026, 11, 25), date(2026, 11, 25))
    assert pedido.vista == vista and pedido.periodo.desde == desde
    assert bool(pedido.aviso) is aviso


# Acceso


def test_exige_administrador(jefe: User) -> None:
    assert Client().get(RUTA).status_code == 404
    parcial = Client()
    parcial.force_login(jefe)
    assert parcial.get(RUTA).status_code == 302


def test_solo_lectura(cliente: Client) -> None:
    assert cliente.post(RUTA).status_code == 405


def test_en_el_menu_y_enlazado_desde_el_inicio(cliente: Client) -> None:
    html = cliente.get("/panel/").content.decode()
    assert f'href="{RUTA}"' in html
    pagina = cliente.get(RUTA).content.decode()
    assert re.search(rf'<a href="{RUTA}" aria-current="page"', pagina)


# Contenido


def test_semana_en_curso_con_comparacion(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get(RUTA).content.decode()
    assert "Semana del 23 al 29 de noviembre" in html
    assert "Días terminados: del 23 al 24 de noviembre" in html
    assert "Comparado con del 16 al 17 de noviembre" in html
    # 2 de 4 días contra 3 de 4.
    assert _dato(html, "Asistencia") == ("50%", "25 puntos menos")
    assert _dato(html, "Personas") == ("2", "igual")
    assert _dato(html, "Días que debían trabajar") == ("4", "igual")
    assert _dato(html, "Faltas") == ("2", "1 más")
    assert _dato(html, "Retardos") == ("1", "1 más")


def test_graficas_por_dia_y_por_zona(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get(RUTA).content.decode()
    assert "Lunes 23 de noviembre: 50 % de asistencia" in html
    assert "Lunes 23 de noviembre: 1 faltas" in html
    assert "Lunes 23 de noviembre: 1 retardos" in html
    # Las columnas llevan a Asistencia de ese día.
    assert "/panel/asistencia/?fecha=2026-11-23&amp;estado=FALTA" in html
    assert "Zona ficticia" in html and "Servicio ficticio, Ciudad ficticia" in html


def test_personas_a_revisar_en_orden(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get(RUTA).content.decode()
    tabla = html.split('id="t-revisar"', 1)[1]
    assert tabla.index("Bruno Resumen") < tabla.index("Ángela Resumen")
    assert f"/panel/empleados/{escenario['bruno'].pk}/?mes=2026-11" in tabla


def test_personas_a_revisar_tope_y_sin_quien_no_tiene_nada(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    for i in range(resumenes.MAX_PERSONAS + 2):
        datos.empleado(f"Falta {chr(65 + i)} Ficticia")
    puntual = datos.empleado("Puntual Siempre Ficticia")
    datos.jornada(puntual, LUNES)
    datos.jornada(puntual, MARTES)
    tabla = cliente.get(RUTA).content.decode().split('id="t-revisar"', 1)[1]
    assert tabla.count('<a class="nombre"') == resumenes.MAX_PERSONAS
    assert "Puntual Siempre" not in tabla


def test_mes_en_curso(cliente: Client, escenario: dict[str, Empleado]) -> None:
    html = cliente.get(RUTA, {"vista": "mes"}).content.decode()
    assert '<h2 id="t-periodo">Noviembre de 2026</h2>' in html
    assert "Días terminados: del 1 al 24 de noviembre" in html
    assert "Comparado con del 1 al 24 de octubre" in html
    assert re.search(r'<a href="[^"]*vista=mes[^"]*" aria-current="page">Mes</a>', html)


def test_navegar_a_la_semana_anterior_y_volver(
    cliente: Client, escenario: dict[str, Empleado]
) -> None:
    html = cliente.get(RUTA).content.decode()
    assert "Semana siguiente" not in html and "Esta semana" not in html
    anterior = re.search(r'<a class="boton claro mini" href="([^"]+)">Semana anterior', html)
    assert anterior
    pasada = cliente.get(anterior.group(1).replace("&amp;", "&")).content.decode()
    assert "Semana del 16 al 22 de noviembre" in pasada and "Periodo completo" in pasada
    # La siguiente ya es la de hoy: no se repite "Esta semana".
    assert "Semana siguiente" in pasada and "Esta semana" not in pasada
    vieja = cliente.get(RUTA, {"fecha": "2026-11-04"}).content.decode()
    assert "Semana siguiente" in vieja and "Esta semana" in vieja
    # La semana completa se compara con la semana completa anterior.
    assert "Comparado con del 9 al 15 de noviembre" in pasada
    # Lunes a sábado son laborables: Bruno falta el 17 y nadie checa del 18 al 21 (1 + 4 x 2).
    assert _dato(pasada, "Faltas")[0] == "9"


def test_semana_sin_dias_terminados(
    cliente: Client, monkeypatch: pytest.MonkeyPatch, escenario: dict[str, Empleado]
) -> None:
    # Lunes 23 a mediodía: todavía no termina ningún día de la semana.
    _reloj(monkeypatch, datetime(2026, 11, 23, 18, 0, tzinfo=UTC))
    html = cliente.get(RUTA).content.decode()
    assert "Todavía no termina ningún día de esta semana" in html
    assert "Semana anterior" in html
    assert 'id="t-revisar"' not in html


def test_filtro_por_empresa_y_lugar(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    otra = Empresa.objects.create(nombre="Otra empresa ficticia")
    zona = Zona.objects.create(nombre="Zona norte ficticia")
    servicio = Servicio.objects.create(
        ciudad=Ciudad.objects.create(zona=zona, nombre="Ciudad norte"), nombre="Servicio norte"
    )
    puesto = Puesto.objects.create(
        servicio=servicio, nombre="Caseta", zona_horaria="America/Cancun"
    )
    datos.empleado("Carmen Otra Ficticia", empresa=otra, puesto=puesto)
    todo = cliente.get(RUTA).content.decode()
    assert _dato(todo, "Personas")[0] == "3"
    cliente.post("/panel/empresa/", {"empresa": escenario["angela"].empresa_id})  # D-161
    por_empresa = cliente.get(RUTA).content.decode()
    assert _dato(por_empresa, "Personas")[0] == "2" and "Carmen Otra" not in por_empresa
    assert "Quitar filtros" not in por_empresa  # la empresa no se quita desde la página
    cliente.post("/panel/empresa/", {"empresa": "todas"})
    por_zona = cliente.get(RUTA, {"zona": zona.pk}).content.decode()
    assert _dato(por_zona, "Personas")[0] == "1" and "Carmen Otra" in por_zona
    # Los filtros se conservan al cambiar de semana o de vista.
    assert f"zona={zona.pk}" in por_zona.split("Semana anterior")[0].rsplit("href=", 1)[1]
    assert "Quitar filtros" in por_zona and "Quitar filtros" not in todo


def test_baja_antes_del_periodo_no_cuenta(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    ida = datos.empleado("Dolores Baja Ficticia")
    ida.fecha_baja = date(2026, 11, 20)
    ida.save()
    html = cliente.get(RUTA).content.decode()
    assert _dato(html, "Personas")[0] == "2"
    # En la semana anterior sí estaba: cuenta en la comparación de faltas.
    assert _dato(html, "Faltas") == ("2", "1 menos")


def test_sin_personal(cliente: Client) -> None:
    html = cliente.get(RUTA).content.decode()
    assert _dato(html, "Asistencia")[1] == "sin comparación"
    assert _dato(html, "Personas") == ("0", "igual")
    assert "Nadie tiene faltas ni retardos en el periodo" in html


def test_nombres_se_escapan(cliente: Client, datos: Datos) -> None:
    datos.empleado("<script>alert(1)</script> Ficticio")
    html = cliente.get(RUTA).content.decode()
    assert "<script>alert(1)" not in html and "&lt;script&gt;" in html


def test_consultas_fijas_sin_importar_cuantos_empleados(cliente: Client, datos: Datos) -> None:
    def contar() -> int:
        with CaptureQueriesContext(connection) as c:
            assert cliente.get(RUTA, {"vista": "mes"}).status_code == 200
        return len(c)

    for i in range(3):
        datos.jornada(datos.empleado(f"Primero {chr(65 + i)} Ficticio"), LUNES)
    pocas = contar()
    for i in range(12):
        datos.jornada(datos.empleado(f"Segundo {chr(65 + i)} Ficticio"), LUNES)
    assert contar() == pocas


def test_filtros_raros_se_ignoran(cliente: Client, escenario: dict[str, Empleado]) -> None:
    normal = _dato(cliente.get(RUTA).content.decode(), "Personas")
    for raros in (
        {"zona": "abc"},
        {"empresa": "-1"},
        {"servicio": "1 OR 1=1"},
        {"ciudad": "9" * 20},
        {"tipo": "JEFE"},
    ):
        r = cliente.get(RUTA, raros)
        assert r.status_code == 200
        assert _dato(r.content.decode(), "Personas") == normal, raros


def test_pestanas_llevan_al_periodo_de_hoy_o_al_del_primer_dia(cliente: Client) -> None:
    def pestana(html: str, texto: str) -> str:
        m = re.search(rf'<a href="([^"]+)"[^>]*>{texto}</a>', html.split('class="pestanas"')[1])
        assert m, texto
        return m.group(1).replace("&amp;", "&")

    mes = cliente.get(RUTA, {"vista": "mes"}).content.decode()
    semana = cliente.get(pestana(mes, "Semana")).content.decode()
    assert "Semana del 23 al 29 de noviembre" in semana
    octubre = cliente.get(RUTA, {"vista": "mes", "fecha": "2026-10-15"}).content.decode()
    assert "Semana del 28 sep al 4 oct" in cliente.get(pestana(octubre, "Semana")).content.decode()


def test_reportes_ya_no_dice_que_exportar_llega_despues(cliente: Client) -> None:
    html = cliente.get("/panel/reportes/").content.decode()
    assert "llega después" not in html
    assert "se abre con la contraseña del mes" in html
