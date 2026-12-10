"""Panel, parte 9b: verificación obligatoria antes de exportar (P-007, D-139).

Todo lo que decide se comprueba en el servidor: aquí se prueba sin navegador,
mandando lo que mandaría un navegador (o uno que hace trampa). Datos ficticios.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from django.contrib.auth.models import User
from django.test import Client

from asistencia.auditoria.models import Bitacora
from asistencia.catalogos.models import Empresa, Puesto
from asistencia.dispositivos.models import Dispositivo
from asistencia.personal.models import Empleado, MovimientoEmpleado
from asistencia.registros.incidencias import marcar_revisada
from asistencia.reportes import contenido as c
from asistencia.reportes import verificacion as ver
from asistencia.reportes.models import VerificacionReporte
from tests.integracion.test_panel_reportes import (
    JUEVES,
    LUNES,
    MARTES,
    MIERCOLES,
    Datos,
    _url,
)
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

INICIO = datetime(2026, 12, 9, 18, 0, tzinfo=UTC)
SABADO = date(2026, 12, 5)


class Reloj:
    """Reloj del servidor que la prueba adelanta."""

    ahora = INICIO

    @classmethod
    def now(cls) -> datetime:
        return cls.ahora


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> type[Reloj]:
    from asistencia.panel import reportes, views

    Reloj.ahora = INICIO
    monkeypatch.setattr(views, "timezone", Reloj)
    monkeypatch.setattr(reportes, "timezone", Reloj)
    return Reloj


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_verifica", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def datos(dispositivo: Dispositivo, puesto: Puesto, empresa: Empresa) -> Datos:
    return Datos(dispositivo, puesto, empresa)


def _semana_completa(datos: Datos, e: Empleado) -> None:
    for i in range(6):  # lunes a sábado
        datos.jornada(e, LUNES + timedelta(days=i))


@pytest.fixture
def escenario(datos: Datos) -> dict[str, Empleado]:
    """Una persona sin anomalías y dos con anomalías."""
    bien = datos.empleado("Alma Cumplida Ficticia")
    _semana_completa(datos, bien)
    retardo = datos.empleado("Beto Retardo Ficticio")
    for i in range(6):
        dia = LUNES + timedelta(days=i)
        datos.jornada(retardo, dia, entrada=30 if dia == JUEVES else 0)
    faltas = datos.empleado("Ceci Faltas Ficticia")
    datos.jornada(faltas, LUNES)
    datos.jornada(faltas, MARTES, entrada=25)  # retardo; miércoles a sábado: faltas
    return {"bien": bien, "retardo": retardo, "faltas": faltas}


def _iniciar(cliente: Client, datos: Datos, **extra: str) -> VerificacionReporte:
    r = cliente.post("/panel/reportes/verificar/", _url(datos, **extra))
    assert r.status_code == 302, r.content
    v = VerificacionReporte.objects.get(confirmada_en__isnull=True)
    assert r["Location"] == f"/panel/reportes/verificacion/{v.pk}/"
    return v


def _pagina(cliente: Client, v: VerificacionReporte) -> str:
    r = cliente.get(f"/panel/reportes/verificacion/{v.pk}/")
    assert r.status_code == 200
    return r.content.decode()


def _estado(v: VerificacionReporte) -> ver.Estado:
    v.refresh_from_db()
    reporte = ver.reporte_de(v, Reloj.ahora)
    assert reporte is not None
    return ver.estado_de(v, reporte, Reloj.ahora)


def _huella(v: VerificacionReporte, e: Empleado) -> str:
    return next(p.huella for p in _estado(v).personas if p.persona.empleado_id == e.pk)


def _marcar(cliente: Client, v: VerificacionReporte, e: Empleado, huella: str | None = None):  # type: ignore[no-untyped-def]
    return cliente.post(
        f"/panel/reportes/verificacion/{v.pk}/revisada/",
        {"empleado": str(e.pk), "huella": huella if huella is not None else _huella(v, e)},
        HTTP_ACCEPT="application/json",
    )


def _final(cliente: Client, v: VerificacionReporte, huella: str | None = None):  # type: ignore[no-untyped-def]
    v.refresh_from_db()
    return cliente.post(
        f"/panel/reportes/verificacion/{v.pk}/final/",
        {"huella": huella if huella is not None else v.huella},
        HTTP_ACCEPT="application/json",
    )


def _todo_listo(cliente: Client, v: VerificacionReporte, personas: list[Empleado]) -> None:
    for e in personas:
        assert _marcar(cliente, v, e).status_code == 200
    assert _final(cliente, v).status_code == 200
    Reloj.ahora += timedelta(seconds=60)


def _confirmar(cliente: Client, v: VerificacionReporte) -> str:
    r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/confirmar/", follow=True)
    return r.content.decode()


# --- Contenido -----------------------------------------------------------------


def test_anomalias_del_reporte(datos: Datos, escenario: dict[str, Empleado]) -> None:
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    from asistencia.dominio.periodos import TipoPeriodo, periodo_de

    r = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, LUNES), INICIO)
    por_nombre = {p.nombre: p for p in r.personas}
    assert por_nombre["Alma Cumplida Ficticia"].anomalias == []
    faltas = por_nombre["Ceci Faltas Ficticia"].anomalias
    assert [a.fecha for a in faltas] == [MARTES, MIERCOLES, JUEVES, date(2026, 12, 4), SABADO]
    assert faltas[0].codigos == ("RETARDO",) and faltas[0].texto == "Retardo"
    assert faltas[1].claves == ("2026-12-02:FALTA",)
    # La anomalía es exactamente el día con la casilla en "Sí".
    for p in r.personas:
        assert [d.fecha for d in p.dias if d.con_incidencias] == [a.fecha for a in p.anomalias]
    # La huella no depende de la hora en que se generó, sí del contenido.
    otra = c.armar(
        datos.empresa,
        alcance,
        periodo_de(TipoPeriodo.SEMANAL, LUNES),
        INICIO + timedelta(hours=1),
    )
    assert otra.huella == r.huella
    datos.checar(escenario["faltas"], "ENTRADA", MIERCOLES, 7)
    cambiado = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, LUNES), INICIO)
    assert cambiado.huella != r.huella


def test_dia_sin_calcular_es_anomalia(datos: Datos) -> None:
    datos.empleado("Dora Sin Horario Ficticia", horario=False)
    from asistencia.dominio.periodos import TipoPeriodo, periodo_de

    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    r = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, LUNES), INICIO)
    [p] = r.personas
    assert {a.codigos for a in p.anomalias} == {(c.SIN_CALCULAR,)}
    assert len(p.anomalias) == 7


# --- Acceso --------------------------------------------------------------------


def test_boton_verificar_solo_con_personas(cliente: Client, datos: Datos) -> None:
    html = cliente.get("/panel/reportes/", _url(datos)).content.decode()
    assert "Verificar para exportar" not in html  # nadie en el reporte
    datos.empleado("Eva Boton Ficticia")
    html = cliente.get("/panel/reportes/", _url(datos)).content.decode()
    assert "Verificar para exportar" in html and "al menos 60 segundos" in html


def test_sin_sesion_ni_segundo_factor(
    client: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente_verificado(jefe), datos)
    sin_factor = Client()
    sin_factor.force_login(jefe)
    for c_, esperado in ((client, 404), (sin_factor, 302)):
        respuestas = [
            c_.get(f"/panel/reportes/verificacion/{v.pk}/"),
            c_.post("/panel/reportes/verificar/", _url(datos)),
            c_.post(f"/panel/reportes/verificacion/{v.pk}/confirmar/"),
        ]
        for r in respuestas:
            assert r.status_code == esperado
            if esperado == 302:
                assert r["Location"] == "/administracion/segundo-factor/"
    v.refresh_from_db()
    assert v.confirmada_en is None


def test_la_verificacion_de_otro_no_existe(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    otro = cliente_verificado(User.objects.create_user(username="otro_admin", is_staff=True))
    rutas = ("", "revisada/", "final/", "confirmar/")
    assert otro.get(f"/panel/reportes/verificacion/{v.pk}/").status_code == 404
    for ruta in rutas[1:]:
        r = otro.post(
            f"/panel/reportes/verificacion/{v.pk}/{ruta}",
            {"empleado": str(escenario["faltas"].pk), "huella": v.huella},
        )
        assert r.status_code == 404
    v.refresh_from_db()
    assert v.revisadas == {} and v.recorrido_en is None and v.confirmada_en is None
    assert cliente.get(f"/panel/reportes/verificacion/{uuid.uuid4()}/").status_code == 404
    assert cliente.get("/panel/reportes/verificacion/123/").status_code == 404


def test_metodos(cliente: Client, datos: Datos, escenario: dict[str, Empleado]) -> None:
    v = _iniciar(cliente, datos)
    assert cliente.get("/panel/reportes/verificar/").status_code == 405
    assert cliente.get(f"/panel/reportes/verificacion/{v.pk}/revisada/").status_code == 405
    assert cliente.get(f"/panel/reportes/verificacion/{v.pk}/final/").status_code == 405
    assert cliente.post(f"/panel/reportes/verificacion/{v.pk}/").status_code == 405


# --- Empezar ---------------------------------------------------------------------


def test_iniciar_y_retomar(cliente: Client, datos: Datos, escenario: dict[str, Empleado]) -> None:
    v = _iniciar(cliente, datos)
    assert (v.nivel, v.lugar_id, v.periodo, v.desde) == (
        "servicio",
        datos.servicio.pk,
        "SEMANAL",
        LUNES,
    )
    assert _marcar(cliente, v, escenario["faltas"]).status_code == 200
    assert _final(cliente, v).status_code == 200
    Reloj.ahora += timedelta(minutes=5)
    # Doble envío o retomarla después: la misma, con sus marcas; tiempo y recorrido de nuevo.
    otra = _iniciar(cliente, datos)
    assert otra.pk == v.pk
    assert VerificacionReporte.objects.count() == 1
    assert str(escenario["faltas"].pk) in otra.revisadas
    assert otra.recorrido_en is None and otra.contando_desde == Reloj.ahora


def test_iniciar_con_datos_raros(cliente: Client, datos: Datos) -> None:
    datos.empleado("Fede Raro Ficticio")
    for extra in (
        {"empresa": "abc"},
        {"empresa": "99999"},
        {"lugar": "servicio-1; DROP"},
        {"lugar": "estado-1"},
        {"periodo": "QUINCENAL"},
        {"periodo": ""},
    ):
        r = cliente.post("/panel/reportes/verificar/", _url(datos, **extra))
        assert r.status_code == 302 and r["Location"].startswith("/panel/reportes/?")
    assert not VerificacionReporte.objects.exists()


def test_sin_personas_no_se_verifica(cliente: Client, datos: Datos) -> None:
    r = cliente.post("/panel/reportes/verificar/", _url(datos), follow=True)
    assert "no hay nada que verificar" in r.content.decode()
    assert not VerificacionReporte.objects.exists()


# --- Pantalla ----------------------------------------------------------------------


def test_pantalla_lista_anomalias_por_persona(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    html = _pagina(cliente, v)
    assert "Verificar el reporte antes de exportar" in html
    assert 'id="p-' + str(escenario["faltas"].pk) + '"' in html
    assert 'id="p-' + str(escenario["bien"].pk) + '"' not in html  # sin anomalías
    assert "faltan 2 de 2 personas por marcar como revisadas" in html
    assert "faltan 60 segundos" in html
    assert "falta bajar hasta el final" in html
    # Sin JavaScript el botón no se apaga (el servidor decide); el JS lo apaga.
    assert 'id="boton-exportar" aria-describedby="faltantes"' in html
    # El reporte completo va debajo, con la nota de zona.
    assert "Alma Cumplida Ficticia" in html and "hora local de su puesto" in html
    assert f"/panel/empleados/{escenario['faltas'].pk}/?mes=2026-12" in html
    assert 'target="_blank" rel="noopener"' in html


def test_nombres_se_escapan(cliente: Client, datos: Datos) -> None:
    datos.empleado("<script>alert(1)</script> Ficticio")
    v = _iniciar(cliente, datos)
    html = _pagina(cliente, v)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


# --- Marcar ------------------------------------------------------------------------


def test_marcar_y_doble_envio(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    e = escenario["faltas"]
    h = _huella(v, e)
    for _ in range(2):  # doble toque
        r = _marcar(cliente, v, e, h)
        assert r.status_code == 200 and json.loads(r.content) == {"ok": True}
    v.refresh_from_db()
    assert v.revisadas[str(e.pk)] == sorted(
        [
            "2026-12-01:RETARDO",
            "2026-12-02:FALTA",
            "2026-12-03:FALTA",
            "2026-12-04:FALTA",
            "2026-12-05:FALTA",
        ]
    )
    assert _estado(v).pendientes == 1
    assert not Bitacora.objects.filter(accion="REPORTE_VERIFICADO").exists()


def test_marcar_sin_javascript_regresa_a_la_persona(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    e = escenario["faltas"]
    r = cliente.post(
        f"/panel/reportes/verificacion/{v.pk}/revisada/",
        {"empleado": str(e.pk), "huella": _huella(v, e)},
    )
    assert r.status_code == 302
    assert r["Location"] == f"/panel/reportes/verificacion/{v.pk}/#p-{e.pk}"


def test_marcar_con_datos_raros(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    url = f"/panel/reportes/verificacion/{v.pk}/revisada/"
    for empleado in ("abc", "", "-1", "1.5", "\uff11\uff12", "\u0661\u0662", "9" * 12):
        assert cliente.post(url, {"empleado": empleado, "huella": "x"}).status_code == 404
    # Alguien que no tiene anomalías, o que no está en el reporte.
    for e in (escenario["bien"], datos.empleado("Gil Fuera Ficticio", puesto=datos.lejano)):
        r = _marcar(cliente, v, e, "x" * 64)
        assert r.status_code == 409
        assert json.loads(r.content)["mensaje"] == ver.YA_NO_APARECE
    v.refresh_from_db()
    assert v.revisadas == {}


def test_marcar_lo_que_ya_cambio_se_rechaza(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    e = escenario["faltas"]
    vista = _huella(v, e)
    datos.checar(e, "ENTRADA", MIERCOLES, 7)  # mientras tanto cambia su miércoles
    r = _marcar(cliente, v, e, vista)
    assert r.status_code == 409
    assert json.loads(r.content)["mensaje"] == ver.CAMBIO_PERSONA
    v.refresh_from_db()
    assert v.revisadas == {}


def test_revisada_en_incidencias_cuenta(
    cliente: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    e = escenario["faltas"]
    for a in (
        ("RETARDO", MARTES),
        ("FALTA", MIERCOLES),
        ("FALTA", JUEVES),
        ("FALTA", date(2026, 12, 4)),
    ):
        marcar_revisada(e.pk, a[1], a[0], "Se habló con ella", jefe, INICIO)
    v = _iniciar(cliente, datos)
    estado = _estado(v)
    persona = next(p for p in estado.personas if p.persona.empleado_id == e.pk)
    assert not persona.marcada  # el sábado falta
    marcar_revisada(e.pk, SABADO, "FALTA", "Se habló con ella", jefe, INICIO)
    persona = next(p for p in _estado(v).personas if p.persona.empleado_id == e.pk)
    assert persona.marcada and not persona.necesita_marca and not persona.marcada_aqui
    html = _pagina(cliente, v)
    assert "Revisada en Incidencias por admin_verifica" in html
    assert "Todo revisado en Incidencias." in html


# --- Tiempo y recorrido ------------------------------------------------------------


def test_el_tiempo_lo_cuenta_el_servidor(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    for e in (escenario["faltas"], escenario["retardo"]):
        _marcar(cliente, v, e)
    _final(cliente, v)
    Reloj.ahora += timedelta(seconds=59)
    # Aunque el navegador habilite el botón, el servidor dice que no.
    html = _confirmar(cliente, v)
    assert "Esperar 1 segundos más" in html
    assert not Bitacora.objects.filter(accion="REPORTE_VERIFICADO").exists()
    r = cliente.get(f"/panel/reportes/verificacion/{v.pk}/confirmar/")
    assert r.status_code == 302 and r["Location"].endswith("#verificacion")
    Reloj.ahora += timedelta(seconds=1)
    r = cliente.get(f"/panel/reportes/verificacion/{v.pk}/confirmar/")
    assert r.status_code == 200
    assert "¿Está seguro de que el formato es correcto?" in r.content.decode()


def test_sin_recorrido_ni_marcas_no_se_confirma(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    Reloj.ahora += timedelta(minutes=10)
    html = _confirmar(cliente, v)
    assert "Marcar como revisadas a 2 personas" in html
    assert "Bajar hasta el final del reporte." in html
    v.refresh_from_db()
    assert v.confirmada_en is None


def test_recorrido_de_otro_contenido_no_cuenta(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    r = _final(cliente, v, huella="0" * 64)
    assert r.status_code == 409
    v.refresh_from_db()
    assert v.recorrido_en is None
    # Sin JavaScript: el botón al final regresa arriba, donde se ve qué falta
    # (no al final: no debe parecer recorrido con solo cargar la página).
    r = cliente.post(f"/panel/reportes/verificacion/{v.pk}/final/", {"huella": v.huella})
    assert r.status_code == 302 and r["Location"].endswith("#verificacion")
    v.refresh_from_db()
    assert v.recorrido_en == INICIO
    # Al volver a la página enseguida, el recorrido se conserva.
    Reloj.ahora += timedelta(minutes=2)
    assert "llegaste al final del reporte" in _pagina(cliente, v)


# --- Cambios a media verificación ----------------------------------------------------


def test_si_el_reporte_cambia_se_conservan_marcas_y_reinicia_tiempo(
    cliente: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    _todo_listo(cliente, v, [escenario["faltas"], escenario["retardo"]])
    # Antes de confirmar, la persona sin anomalías tiene un retardo nuevo.
    nuevo = datos.empleado("Hugo Nuevo Ficticio")
    _semana_completa(datos, nuevo)
    MovimientoEmpleado.objects.create(
        empleado=escenario["faltas"],
        tipo="FALTA_QUITADA",
        fecha=MIERCOLES,
        motivo="Prueba ficticia",
        autor=jefe,
    )
    html = _confirmar(cliente, v)
    assert ver.REPORTE_CAMBIO in html
    v.refresh_from_db()
    assert v.confirmada_en is None
    assert v.recorrido_en is None and v.contando_desde == Reloj.ahora  # el reinicio quedó guardado
    estado = _estado(v)
    # Sus otras anomalías siguen marcadas; quitar la falta no deja nada nuevo por revisar.
    assert estado.pendientes == 0
    assert estado.segundos_restantes == 60 and not estado.recorrido
    assert not Bitacora.objects.filter(accion="REPORTE_VERIFICADO").exists()


def test_anomalia_nueva_pide_marcar_otra_vez(
    cliente: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    _todo_listo(cliente, v, [escenario["faltas"], escenario["retardo"]])
    # Le marcan falta el lunes, que sí trabajó: anomalía nueva para alguien ya marcado.
    MovimientoEmpleado.objects.create(
        empleado=escenario["faltas"],
        tipo="FALTA_MARCADA",
        fecha=LUNES,
        motivo="Prueba ficticia",
        autor=jefe,
    )
    html = _pagina(cliente, v)
    assert ver.REPORTE_CAMBIO in html
    assert "faltan 1 de 2 personas" in html
    assert "falta bajar hasta el final" in html and "faltan 60 segundos" in html
    estado = _estado(v)
    [pendiente] = [p for p in estado.personas if not p.marcada]
    assert pendiente.persona.empleado_id == escenario["faltas"].pk


# --- Confirmar ---------------------------------------------------------------------


def test_confirmar_deja_constancia(
    cliente: Client, jefe: User, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    # Una corrección mientras verifica (en otra pestaña) y otra de alguien más.
    Bitacora.objects.create(
        actor=jefe,
        accion="CHECADA_AJUSTADA",
        objeto_tipo="Correccion",
        detalle={"empleado": escenario["retardo"].pk},
        creada_en=INICIO + timedelta(seconds=1),
    )
    # Datos de la persona: cuenta. Una falta de otro periodo: no cuenta.
    Bitacora.objects.create(
        actor=jefe,
        accion="EMPLEADO_DATOS",
        objeto_tipo="Empleado",
        objeto_id=str(escenario["faltas"].pk),
        creada_en=INICIO + timedelta(seconds=1),
    )
    Bitacora.objects.create(
        actor=jefe,
        accion="FALTA_MARCADA",
        objeto_tipo="Empleado",
        objeto_id=str(escenario["faltas"].pk),
        detalle={"fecha": "2026-10-01"},
        creada_en=INICIO + timedelta(seconds=1),
    )
    otro = User.objects.create_user(username="otro_corrige", is_staff=True)
    Bitacora.objects.create(
        actor=otro,
        accion="FALTA_MARCADA",
        objeto_tipo="Empleado",
        objeto_id=str(escenario["faltas"].pk),
        creada_en=INICIO + timedelta(seconds=1),
    )
    _todo_listo(cliente, v, [escenario["faltas"], escenario["retardo"]])
    Reloj.ahora += timedelta(seconds=30)
    html = _confirmar(cliente, v)
    assert "Listo: el reporte quedó verificado." in html
    assert "Reporte verificado" in html and "admin_verifica" in html
    v.refresh_from_db()
    assert v.confirmada_en == Reloj.ahora
    [b] = Bitacora.objects.filter(accion="REPORTE_VERIFICADO")
    assert b.actor == jefe and b.objeto_id == str(v.pk)
    d = b.detalle
    assert d["segundos"] == 90
    assert (d["personas"], d["personas_con_anomalias"], d["personas_marcadas"]) == (3, 2, 2)
    assert d["anomalias"] == 6
    assert d["correcciones"] == {"CHECADA_AJUSTADA": 1, "EMPLEADO_DATOS": 1}
    assert d["personas_corregidas"] == 2
    assert d["segundos_minimos"] == 60
    assert (d["desde"], d["hasta"], d["periodo"]) == ("2026-11-30", "2026-12-06", "SEMANAL")
    # Sin datos personales en la bitácora.
    texto = json.dumps(d)
    assert "Ficticia" not in texto and "Ficticio" not in texto
    # Doble envío: una sola constancia.
    html = _confirmar(cliente, v)
    assert ver.YA_CONFIRMADA in html
    assert Bitacora.objects.filter(accion="REPORTE_VERIFICADO").count() == 1
    # Ya no se marca nada en ella.
    assert _marcar(cliente, v, escenario["faltas"], "x").status_code == 409
    # La bitácora lo muestra en palabras.
    html = cliente.get("/panel/bitacora/", {"tipo": "reportes"}).content.decode()
    assert "Verificó el reporte" in html and "semanal de Empresa ficticia" in html
    assert "Tiempo: 1 min 30 s." in html and "Correcciones mientras verificaba: 2." in html
    # Verificar otra vez el mismo reporte empieza una nueva.
    nueva = _iniciar(cliente, datos)
    assert nueva.pk != v.pk and nueva.revisadas == {}


def test_reporte_sin_anomalias(cliente: Client, datos: Datos) -> None:
    _semana_completa(datos, datos.empleado("Ines Sin Nada Ficticia"))
    v = _iniciar(cliente, datos)
    html = _pagina(cliente, v)
    assert "este reporte no tiene anomalías" in html
    _final(cliente, v)
    Reloj.ahora += timedelta(seconds=60)
    assert "Listo: el reporte quedó verificado." in _confirmar(cliente, v)


def test_reporte_anual(cliente: Client, datos: Datos, escenario: dict[str, Empleado]) -> None:
    v = _iniciar(cliente, datos, periodo="ANUAL")
    assert v.desde == date(2026, 1, 1)
    estado = _estado(v)
    assert estado.pendientes == 3  # en el año, también la primera persona tiene faltas
    ids = [p.persona.empleado_id for p in estado.personas]
    _todo_listo(cliente, v, list(Empleado.objects.filter(pk__in=ids)))
    assert "Listo: el reporte quedó verificado." in _confirmar(cliente, v)


def test_confirmar_pantalla_no_vuelve(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    _todo_listo(cliente, v, [escenario["faltas"], escenario["retardo"]])
    html = cliente.get(f"/panel/reportes/verificacion/{v.pk}/confirmar/").content.decode()
    assert "No, volver a revisar" in html and "Sí, el formato es correcto" in html
    assert f'href="/panel/reportes/verificacion/{v.pk}/#anomalias"' in html


def test_volver_tras_inactividad_reinicia_tiempo_y_recorrido(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    v = _iniciar(cliente, datos)
    _todo_listo(cliente, v, [escenario["faltas"], escenario["retardo"]])
    # Cerró la pestaña y volvió después (por el historial, sin "Verificar para exportar").
    Reloj.ahora += ver.INACTIVIDAD + timedelta(seconds=1)
    html = _pagina(cliente, v)
    assert ver.INACTIVA in html
    estado = _estado(v)
    assert estado.pendientes == 0  # sus marcas se quedan
    assert estado.segundos_restantes == 60 and not estado.recorrido
    assert "Volviste después" not in _pagina(cliente, v)  # recargar enseguida, no


def test_confirmada_exige_recorrido_en_la_base(
    cliente: Client, datos: Datos, escenario: dict[str, Empleado]
) -> None:
    from django.db import IntegrityError, transaction

    v = _iniciar(cliente, datos)
    v.confirmada_en = INICIO
    with pytest.raises(IntegrityError), transaction.atomic():
        v.save()


def test_csrf_en_cada_envio(jefe: User, datos: Datos, escenario: dict[str, Empleado]) -> None:
    v = _iniciar(cliente_verificado(jefe), datos)
    estricto = cliente_verificado(jefe)
    estricto.handler.enforce_csrf_checks = True
    for ruta, datos_post in (
        ("/panel/reportes/verificar/", _url(datos)),
        (f"/panel/reportes/verificacion/{v.pk}/revisada/", {"empleado": "1", "huella": "x"}),
        (f"/panel/reportes/verificacion/{v.pk}/final/", {"huella": v.huella}),
        (f"/panel/reportes/verificacion/{v.pk}/confirmar/", {}),
    ):
        assert estricto.post(ruta, datos_post, HTTP_ACCEPT="application/json").status_code == 403
    v.refresh_from_db()
    assert v.recorrido_en is None and v.confirmada_en is None


def test_huella_canonica() -> None:
    contenido = {"b": [date(2026, 12, 2), c.Nivel.ZONA], "a": None}
    esperado = '{"a":null,"b":["2026-12-02","zona"]}'
    import hashlib

    assert c.huella_de(contenido) == "v1:" + hashlib.sha256(esperado.encode()).hexdigest()
    assert c.huella_de({"a": None, "b": [date(2026, 12, 2), "zona"]}) == c.huella_de(contenido)
    with pytest.raises(TypeError):
        c.huella_de({"x": {1, 2}})  # un conjunto no tiene orden: no se acepta
