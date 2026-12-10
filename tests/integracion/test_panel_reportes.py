"""Panel, parte 9a: Reportes (vista previa). Solo lectura; datos ficticios."""

from __future__ import annotations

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
from asistencia.dominio.periodos import TipoPeriodo, periodo_de
from asistencia.panel import reportes, views
from asistencia.personal.models import (
    AsignacionHorario,
    AsignacionPuesto,
    Empleado,
    Horario,
    MovimientoEmpleado,
    TipoMovimiento,
)
from asistencia.personal.servicios import registrar_vacaciones
from asistencia.registros.models import Checada
from asistencia.reportes import contenido as c
from asistencia.reportes.contenido import Resumen
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

# Miércoles 9 de diciembre de 2026, 12 p.m. en el centro (11 a.m. en Cancún).
AHORA = datetime(2026, 12, 9, 18, 0, tzinfo=UTC)
LUNES = date(2026, 11, 30)
MARTES = date(2026, 12, 1)
MIERCOLES = date(2026, 12, 2)
JUEVES = date(2026, 12, 3)
DOMINGO = date(2026, 12, 6)


class _Reloj:
    @staticmethod
    def now() -> datetime:
        return AHORA


@pytest.fixture(autouse=True)
def reloj(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, "timezone", _Reloj)
    monkeypatch.setattr(reportes, "timezone", _Reloj)


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_reportes", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


class Datos:
    def __init__(self, dispositivo: Dispositivo, puesto: Puesto, empresa: Empresa) -> None:
        self.dispositivo, self.puesto, self.empresa = dispositivo, puesto, empresa
        self.servicio = puesto.servicio
        self.horario = Horario.objects.create(
            nombre="Siete", hora_entrada=time(7), duracion_min=480
        )
        otro_servicio = Servicio.objects.create(ciudad=puesto.servicio.ciudad, nombre="Otro")
        self.otro_puesto = Puesto.objects.create(
            servicio=otro_servicio, nombre="Puesto 2", zona_horaria="America/Cancun"
        )
        otra_zona = Zona.objects.create(nombre="Zona lejana")
        otra_ciudad = Ciudad.objects.create(zona=otra_zona, nombre="Ciudad lejana")
        self.lejano = Puesto.objects.create(
            servicio=Servicio.objects.create(ciudad=otra_ciudad, nombre="Lejano"),
            nombre="Puesto 3",
            zona_horaria="America/Tijuana",
        )

    def empleado(
        self,
        nombre: str,
        *,
        horario: bool = True,
        puesto: Puesto | None = None,
        empresa: Empresa | None = None,
        alta: date = date(2026, 1, 1),
        baja: date | None = None,
    ) -> Empleado:
        e = Empleado.objects.create(
            nombre_completo=nombre,
            tipo="GUARDIA",
            empresa=empresa or self.empresa,
            puesto=puesto or self.puesto,
            fecha_alta=alta,
            fecha_baja=baja,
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

    def jornada(self, e: Empleado, fecha: date, entrada: int = 0, comida: bool = True) -> None:
        self.checar(e, "ENTRADA", fecha, 7, entrada)
        if comida:
            self.checar(e, "SALIDA_COMIDA", fecha, 12)
            self.checar(e, "REGRESO_COMIDA", fecha, 13)
        self.checar(e, "SALIDA", fecha, 15)


@pytest.fixture
def datos(dispositivo: Dispositivo, puesto: Puesto, empresa: Empresa) -> Datos:
    return Datos(dispositivo, puesto, empresa)


def _semana(datos: Datos, lugar: c.Alcance | None = None) -> c.Reporte:
    alcance = lugar or c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    return c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.SEMANAL, LUNES), AHORA)


def _persona(r: c.Reporte, nombre: str) -> c.PersonaReporte:
    return next(x for x in r.personas if x.nombre == nombre)


def _dia(persona: c.PersonaReporte, fecha: date) -> c.DiaReporte:
    return next(d for d in persona.dias if d.fecha == fecha)


# --- Contenido ---------------------------------------------------------------


def test_semana_completa_con_cada_caso(datos: Datos) -> None:
    e = datos.empleado("Ana Reporte Ficticia")
    datos.jornada(e, LUNES)
    datos.jornada(e, MARTES, entrada=20)  # retardo
    # Miércoles sin nada: falta.
    datos.jornada(e, JUEVES, comida=False)
    r = _semana(datos)
    p = _persona(r, "Ana Reporte Ficticia")
    assert [d.fecha for d in p.dias] == [LUNES, *(date(2026, 12, i) for i in range(1, 7))]
    lunes = _dia(p, LUNES)
    assert (lunes.entrada, lunes.comida, lunes.salida) == (
        "7:00 a.m.",
        "Sí, 12:00 p.m. a 1:00 p.m.",
        "3:00 p.m.",
    )
    assert not lunes.con_incidencias and lunes.incidencias == ()
    assert "Retardo" in _dia(p, MARTES).incidencias
    miercoles = _dia(p, MIERCOLES)
    assert miercoles.con_incidencias and miercoles.incidencias == ("Falta",)
    assert miercoles.entrada == "Sin registro"
    assert _dia(p, JUEVES).comida == "No"
    assert "Día de descanso." in _dia(p, DOMINGO).observaciones
    assert p.resumen.laborales == 6 and p.resumen.asistencias == 3
    assert p.resumen.faltas == 3 and p.resumen.retardos == 1
    assert r.resumen == p.resumen
    assert "Puesto 1" in p.puesto and "Servicio ficticio" in p.puesto
    assert not r.incompleto


def test_solo_la_empresa_y_el_lugar_pedidos(datos: Datos) -> None:
    otra = Empresa.objects.create(nombre="Otra empresa ficticia")
    datos.empleado("Ana Aqui Ficticia")
    datos.empleado("Beto Otraempresa Ficticio", empresa=otra)
    datos.empleado("Caro Otroservicio Ficticia", puesto=datos.otro_puesto)
    datos.empleado("Dani Lejos Ficticia", puesto=datos.lejano)

    def nombres(r: c.Reporte) -> list[str]:
        return [x.nombre for x in r.personas]

    assert nombres(_semana(datos)) == ["Ana Aqui Ficticia"]
    ciudad = c.Alcance(c.Nivel.CIUDAD, datos.servicio.ciudad_id, "Ciudad")
    assert nombres(_semana(datos, ciudad)) == ["Ana Aqui Ficticia", "Caro Otroservicio Ficticia"]
    zona = c.Alcance(c.Nivel.ZONA, datos.lejano.servicio.ciudad.zona_id, "Zona")
    assert nombres(_semana(datos, zona)) == ["Dani Lejos Ficticia"]


def test_cambio_de_puesto_reparte_los_dias(datos: Datos, jefe: User) -> None:
    e = datos.empleado("Eva Cambio Ficticia")
    AsignacionPuesto.objects.create(empleado=e, puesto=datos.puesto, vigente_desde=date(2026, 1, 1))
    AsignacionPuesto.objects.create(
        empleado=e, puesto=datos.otro_puesto, vigente_desde=JUEVES, autor=jefe
    )
    Empleado.objects.filter(pk=e.pk).update(puesto=datos.otro_puesto)
    antes = _persona(_semana(datos), "Eva Cambio Ficticia")
    assert [d.fecha for d in antes.dias] == [LUNES, MARTES, MIERCOLES]
    assert "Puesto 1" in antes.puesto
    otro = c.Alcance(c.Nivel.SERVICIO, datos.otro_puesto.servicio_id, "Otro")
    despues = _persona(_semana(datos, otro), "Eva Cambio Ficticia")
    assert despues.dias[0].fecha == JUEVES and despues.dias[-1].fecha == DOMINGO
    # En la ciudad sale toda la semana, y el día en el otro puesto lo dice.
    ciudad = c.Alcance(c.Nivel.CIUDAD, datos.servicio.ciudad_id, "Ciudad")
    toda = _persona(_semana(datos, ciudad), "Eva Cambio Ficticia")
    assert len(toda.dias) == 7
    assert "Puesto 2" in toda.puesto
    assert "Puesto 1" in _dia(toda, LUNES).ubicacion


def test_alta_y_baja_dentro_del_periodo(datos: Datos) -> None:
    datos.empleado("Fer Alta Ficticio", alta=MIERCOLES)
    datos.empleado("Gil Baja Ficticio", baja=MARTES)
    datos.empleado("Hugo Antes Ficticio", baja=date(2026, 11, 29))
    r = _semana(datos)
    assert next(d.fecha for d in _persona(r, "Fer Alta Ficticio").dias) == MIERCOLES
    assert [d.fecha for d in _persona(r, "Gil Baja Ficticio").dias] == [LUNES, MARTES]
    assert "Hugo Antes Ficticio" not in [x.nombre for x in r.personas]


def test_vacaciones_y_dia_sin_calcular(datos: Datos, jefe: User) -> None:
    v = datos.empleado("Ines Vacaciones Ficticia")
    registrar_vacaciones(v.pk, LUNES, MARTES, jefe)
    datos.empleado("Juan Sinhorario Ficticio", horario=False)
    r = _semana(datos)
    vac = _persona(r, "Ines Vacaciones Ficticia")
    assert "Vacaciones." in _dia(vac, LUNES).observaciones
    assert vac.resumen.vacaciones == 2 and vac.resumen.faltas == 4
    sin = _persona(r, "Juan Sinhorario Ficticio")
    assert sin.resumen.sin_calcular == 7
    assert all(d.con_incidencias for d in sin.dias)
    assert _dia(sin, LUNES).observaciones[0].startswith("No se pudo calcular")


def test_falta_marcada_lleva_fecha_y_hora_de_registro(datos: Datos, jefe: User) -> None:
    e = datos.empleado("Karla Marcada Ficticia")
    datos.jornada(e, LUNES)
    MovimientoEmpleado.objects.create(
        empleado=e,
        tipo=TipoMovimiento.FALTA_MARCADA,
        fecha=LUNES,
        motivo="Prueba ficticia",
        autor=jefe,
        creada_en=datetime(2026, 12, 3, 16, 15, tzinfo=UTC),
    )
    dia = _dia(_persona(_semana(datos), "Karla Marcada Ficticia"), LUNES)
    assert dia.incidencias == ("Falta marcada",)
    assert any(
        o.startswith("Falta marcada por un administrador; registrado el jueves 3 de diciembre")
        and "10:15 a.m." in o
        for o in dia.observaciones
    )


def test_mes_en_curso_solo_dias_cerrados(datos: Datos) -> None:
    datos.empleado("Luis Mes Ficticio")
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    r = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.MENSUAL, AHORA.date()), AHORA)
    assert r.incompleto and r.cubierto is not None
    assert r.cubierto.hasta == date(2026, 12, 8)
    assert len(r.personas[0].dias) == 8
    hoy = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.DIARIO, AHORA.date()), AHORA)
    assert hoy.cubierto is None and hoy.personas == []


def test_anual_resume_por_mes(datos: Datos) -> None:
    e = datos.empleado("Mara Anual Ficticia", alta=date(2026, 11, 1))
    datos.jornada(e, LUNES)
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    r = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.ANUAL, LUNES), AHORA)
    p = r.personas[0]
    assert r.anual and p.dias == []
    assert [m.texto for m in p.meses] == ["Noviembre de 2026", "Diciembre de 2026"]
    total = p.meses[0].resumen + p.meses[1].resumen
    assert total == p.resumen and p.resumen.asistencias == 1


@pytest.mark.parametrize("tipo", [TipoPeriodo.SEMANAL, TipoPeriodo.MENSUAL])
def test_consultas_fijas(datos: Datos, jefe: User, tipo: TipoPeriodo) -> None:
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    periodo = periodo_de(tipo, LUNES)

    def sembrar(prefijo: str, n: int) -> None:
        for i in range(n):
            e = datos.empleado(f"{prefijo} {chr(65 + i)} Ficticio")
            datos.jornada(e, LUNES)
            AsignacionPuesto.objects.create(empleado=e, puesto=datos.puesto, vigente_desde=LUNES)
            registrar_vacaciones(e.pk, MIERCOLES, JUEVES, jefe)
            MovimientoEmpleado.objects.create(
                empleado=e,
                tipo=TipoMovimiento.FALTA_MARCADA,
                fecha=MARTES,
                motivo="Prueba ficticia",
                autor=jefe,
            )

    sembrar("Pocos", 2)
    with CaptureQueriesContext(connection) as pocos:
        c.armar(datos.empresa, alcance, periodo, AHORA)
    sembrar("Muchos", 6)
    with CaptureQueriesContext(connection) as muchos:
        r = c.armar(datos.empresa, alcance, periodo, AHORA)
    assert len(r.personas) == 8
    assert len(muchos) == len(pocos)


# --- Pantalla ----------------------------------------------------------------


def _url(datos: Datos, **extra: str) -> dict[str, str]:
    return {
        "empresa": str(datos.empresa.pk),
        "lugar": f"servicio-{datos.servicio.pk}",
        "periodo": "SEMANAL",
        "fecha": "2026-12-02",
        **extra,
    }


def test_sin_sesion_no_ve_nada(client: Client, datos: Datos) -> None:
    datos.empleado("Nora Oculta Ficticia")
    r = client.get("/panel/reportes/", _url(datos))
    assert r.status_code == 404
    assert "Nora Oculta Ficticia" not in r.content.decode()


def test_sin_elegir_solo_el_formulario(cliente: Client, datos: Datos) -> None:
    html = cliente.get("/panel/reportes/").content.decode()
    assert "Ver reporte" in html and "Reporte de asistencia" not in html
    assert 'href="/panel/reportes/"' in html  # el menú ya lleva a Reportes


def test_vista_previa_semanal(cliente: Client, datos: Datos) -> None:
    e = datos.empleado("Olga Vista Ficticia")
    datos.jornada(e, LUNES)
    r = cliente.get("/panel/reportes/", _url(datos))
    html = r.content.decode()
    assert r.status_code == 200
    assert "Reporte de asistencia semanal" in html
    assert "Del lunes 30 de noviembre de 2026 al domingo 6 de diciembre de 2026" in html
    assert "Olga Vista Ficticia" in html
    assert "Sí, 12:00 p.m. a 1:00 p.m." in html
    assert "Empresa ficticia" in html
    assert "Servicio ficticio, Ciudad ficticia, Zona ficticia" in html
    assert "<dt>Servicio</dt>" in html and "Servicio Servicio" not in html
    assert "hora local de su puesto" in html


def test_vista_previa_anual_y_vacia(cliente: Client, datos: Datos) -> None:
    datos.empleado("Pablo Anual Ficticio")
    html = cliente.get("/panel/reportes/", _url(datos, periodo="ANUAL")).content.decode()
    assert "Total del año" in html and "Noviembre de 2026" in html
    hoy = cliente.get("/panel/reportes/", _url(datos, periodo="DIARIO", fecha="2026-12-09"))
    assert "todavía no tiene días cerrados" in hoy.content.decode()
    otro = cliente.get(
        "/panel/reportes/", _url(datos, lugar=f"zona-{datos.lejano.servicio.ciudad.zona_id}")
    )
    assert "trabajó en este lugar" in otro.content.decode()


@pytest.mark.parametrize(
    ("campo", "valor", "aviso"),
    [
        ("lugar", "zona-0", "El lugar elegido no existe."),
        ("lugar", "zona-abc", "El lugar elegido no existe."),
        ("lugar", "puesto-1", "El lugar elegido no existe."),
        ("lugar", "servicio-99999999", "El lugar elegido no existe."),
        ("lugar", "servicio-1 OR 1=1", "El lugar elegido no existe."),
        ("lugar", "servicio-" + "9" * 40, "El lugar elegido no existe."),
        ("empresa", "\uff11", "La empresa elegida no existe."),  # dígito de ancho completo
        ("empresa", "-1", "La empresa elegida no existe."),
        ("empresa", "999999", "La empresa elegida no existe."),
        ("periodo", "diario", "El periodo elegido no es válido."),
        ("periodo", "ANUAL'", "El periodo elegido no es válido."),
        ("fecha", "9999-12-31", "Esa fecha todavía no llega; se usa ayer."),
        ("fecha", "2026-02-30", "La fecha no es válida; se usa ayer."),
        ("fecha", "2026-12-10", "Esa fecha todavía no llega; se usa ayer."),  # mañana
        ("fecha", "1999-01-01", "La fecha es demasiado antigua; se usa ayer."),
        ("fecha", "02/12/2026", "La fecha no es válida; se usa ayer."),
    ],
)
def test_entradas_raras_avisan_sin_error(
    cliente: Client, datos: Datos, campo: str, valor: str, aviso: str
) -> None:
    datos.empleado("Quique Raro Ficticio")
    r = cliente.get("/panel/reportes/", _url(datos, **{campo: valor}))
    html = r.content.decode()
    assert r.status_code == 200
    assert aviso in html
    if campo != "fecha":
        assert "Quique Raro Ficticio" not in html


def test_fecha_rara_usa_ayer_y_muestra_el_reporte(cliente: Client, datos: Datos) -> None:
    datos.empleado("Rita Ayer Ficticia")
    html = cliente.get(
        "/panel/reportes/", _url(datos, periodo="DIARIO", fecha="2026-13-01")
    ).content.decode()
    assert "Martes 8 de diciembre de 2026" in html and "Rita Ayer Ficticia" in html


def test_falta_un_dato(cliente: Client, datos: Datos) -> None:
    html = cliente.get("/panel/reportes/", {"empresa": str(datos.empresa.pk)}).content.decode()
    assert "Elige la empresa, el lugar y el periodo" in html


def test_solo_lectura(cliente: Client, datos: Datos) -> None:
    assert cliente.post("/panel/reportes/", _url(datos)).status_code == 405


def test_nombres_se_escapan(cliente: Client, datos: Datos) -> None:
    Servicio.objects.filter(pk=datos.servicio.pk).update(nombre="<b>Servicio</b>")
    datos.empleado("Sara Escape Ficticia")
    html = cliente.get("/panel/reportes/", _url(datos)).content.decode()
    assert "<b>Servicio</b>" not in html and "&lt;b&gt;Servicio&lt;/b&gt;" in html


def test_comida_no_dice_no_cuando_no_se_sabe(datos: Datos, jefe: User) -> None:
    sin = datos.empleado("Tomas Sinhorario Ficticio", horario=False)
    datos.jornada(sin, LUNES)
    vac = datos.empleado("Ursula Vacaciones Ficticia")
    registrar_vacaciones(vac.pk, LUNES, LUNES, jefe)
    regreso = datos.empleado("Vero Regreso Ficticia")
    datos.checar(regreso, "ENTRADA", LUNES, 7)
    datos.checar(regreso, "REGRESO_COMIDA", LUNES, 13)
    r = _semana(datos)
    assert _dia(_persona(r, "Tomas Sinhorario Ficticio"), LUNES).comida == "Sin calcular"
    assert _dia(_persona(r, "Ursula Vacaciones Ficticia"), LUNES).comida == "Vacaciones"
    assert _dia(_persona(r, "Ursula Vacaciones Ficticia"), DOMINGO).comida == "Descanso"
    assert _dia(_persona(r, "Vero Regreso Ficticia"), LUNES).comida == (
        "Sin salida a comer; regreso a las 1:00 p.m."
    )
    assert _dia(_persona(r, "Vero Regreso Ficticia"), MARTES).comida == "No"


def test_falta_quitada_y_ajuste_deshecho(datos: Datos, jefe: User) -> None:
    quitada = datos.empleado("Wendy Quitada Ficticia")
    deshecha = datos.empleado("Ximena Deshecha Ficticia")
    for e, tipos in ((quitada, ["FALTA_QUITADA"]), (deshecha, ["FALTA_QUITADA", "FALTA_DESHECHA"])):
        for i, tipo in enumerate(tipos):
            MovimientoEmpleado.objects.create(
                empleado=e,
                tipo=tipo,
                fecha=LUNES,
                motivo="Prueba ficticia",
                autor=jefe,
                creada_en=datetime(2026, 12, 3, 16, i, tzinfo=UTC),
            )
    r = _semana(datos)
    q = _persona(r, "Wendy Quitada Ficticia")
    lunes = _dia(q, LUNES)
    assert "Falta" not in lunes.incidencias
    assert any(o.startswith("Falta quitada por un administrador") for o in lunes.observaciones)
    assert q.resumen.laborales == 5 and q.resumen.faltas == 5
    d = _persona(r, "Ximena Deshecha Ficticia")
    assert _dia(d, LUNES).incidencias == ("Falta",)
    assert not any("administrador" in o for o in _dia(d, LUNES).observaciones)
    assert d.resumen.laborales == 6 and d.resumen.faltas == 6


def test_quien_salio_del_lugar_antes_no_cuenta(datos: Datos, jefe: User) -> None:
    """Alguien que hoy está en Tijuana no retrasa el cierre de un lugar en Cancún."""
    e = datos.empleado("Yair Salio Ficticio", puesto=datos.lejano)
    AsignacionPuesto.objects.create(empleado=e, puesto=datos.puesto, vigente_desde=date(2026, 1, 1))
    AsignacionPuesto.objects.create(
        empleado=e, puesto=datos.lejano, vigente_desde=date(2026, 2, 1), autor=jefe
    )
    datos.empleado("Zoe Queda Ficticia")
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    # 12:30 a.m. del 10 en el centro: en Cancún ya es 10; en Tijuana todavía es 9.
    tarde = datetime(2026, 12, 10, 6, 30, tzinfo=UTC)
    r = c.armar(
        datos.empresa, alcance, periodo_de(TipoPeriodo.MENSUAL, LUNES.replace(day=30)), tarde
    )
    assert [x.nombre for x in r.personas] == ["Zoe Queda Ficticia"]
    d = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.MENSUAL, MARTES), tarde)
    assert d.cubierto is not None and d.cubierto.hasta == date(2026, 12, 9)
    # En enero sí trabajó ahí.
    enero = c.armar(
        datos.empresa, alcance, periodo_de(TipoPeriodo.MENSUAL, date(2026, 1, 5)), tarde
    )
    assert "Yair Salio Ficticio" in [x.nombre for x in enero.personas]
    assert len(_persona(enero, "Yair Salio Ficticio").dias) == 31


def test_sin_segundo_factor_no_ve_nada(jefe: User, datos: Datos) -> None:
    datos.empleado("Abril Oculta Ficticia")
    parcial = Client()
    parcial.force_login(jefe)
    r = parcial.get("/panel/reportes/", _url(datos))
    assert r.status_code == 302
    assert "Abril Oculta Ficticia" not in r.content.decode()


def test_lugar_sin_puestos(cliente: Client, datos: Datos) -> None:
    vacia = Zona.objects.create(nombre="Zona sin puestos")
    datos.empleado("Beatriz Otra Ficticia")
    html = cliente.get("/panel/reportes/", _url(datos, lugar=f"zona-{vacia.pk}")).content.decode()
    assert "trabajó en este lugar" in html and "Beatriz Otra Ficticia" not in html


def test_anual_informacion_general_de_los_12_meses(datos: Datos) -> None:
    a = datos.empleado("Carmen Anual Ficticia", alta=date(2026, 2, 1))
    datos.empleado("Diego Anual Ficticio", alta=date(2026, 3, 1))
    datos.jornada(a, date(2026, 3, 2))
    alcance = c.Alcance(c.Nivel.SERVICIO, datos.servicio.pk, "Servicio")
    # 15 de marzo: abril a diciembre todavía no tienen días cerrados.
    marzo = datetime(2026, 3, 15, 18, 0, tzinfo=UTC)
    r = c.armar(datos.empresa, alcance, periodo_de(TipoPeriodo.ANUAL, date(2026, 3, 1)), marzo)
    assert [m.texto for m in r.meses][::11] == ["Enero de 2026", "Diciembre de 2026"]
    assert len(r.meses) == 12
    assert [m.pendiente for m in r.meses] == [False] * 3 + [True] * 9
    enero, febrero, marzo_ = r.meses[:3]
    assert (enero.personas, febrero.personas, marzo_.personas) == (0, 1, 2)
    assert marzo_.resumen.asistencias == 1
    total = Resumen()
    for m in r.meses:
        total += m.resumen
    assert total == r.resumen


def test_anual_en_pantalla(cliente: Client, datos: Datos) -> None:
    datos.empleado("Elisa Anual Ficticia")
    html = cliente.get("/panel/reportes/", _url(datos, periodo="ANUAL")).content.decode()
    assert "Información general de los 12 meses" in html
    assert html.count('data-t="Mes">Enero de 2026<') == 2  # general y de la persona
    assert "Detalle por persona y por mes" in html
    semanal = cliente.get("/panel/reportes/", _url(datos)).content.decode()
    assert "Información general de los 12 meses" not in semanal
