"""Panel, Reglas (D-108, D-130): versión nueva desde hoy o después, con confirmación."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.utils import timezone

from asistencia.auditoria.models import Bitacora
from asistencia.configuracion import servicios
from asistencia.configuracion.models import ConfiguracionReglas, reglas_vigentes
from asistencia.personal.empleados import DatosInvalidos
from tests.integracion.utiles import cliente_verificado

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

LISTA = "/panel/reglas/"
NUEVA = "/panel/reglas/nueva/"
MOTIVO = "Lo pidió el jefe en la junta"


@pytest.fixture
def jefe(db: None) -> User:
    return User.objects.create_user(username="admin_reglas", is_staff=True)


@pytest.fixture
def cliente(jefe: User) -> Client:
    return cliente_verificado(jefe)


@pytest.fixture
def hoy() -> date:
    return servicios.hoy_mas_adelantado()


def _actuales(desde: date) -> servicios.DatosReglas:
    v = servicios.vigente_en(desde)
    assert v is not None
    return servicios.de_version(v, desde)


def _guardar(d: servicios.DatosReglas, actor: User, motivo: str = MOTIVO) -> Any:
    antes = servicios.huella(d.vigente_desde)
    return servicios.guardar(d, antes, motivo, actor, "10.0.0.2")


def _post(d: servicios.DatosReglas, **extra: Any) -> dict[str, Any]:
    return {
        "vigente_desde": d.vigente_desde.isoformat(),
        "tolerancia_entrada_min": str(d.tolerancia_entrada_min),
        "dias_laborales": [str(x) for x in d.dias_laborales],
        "duracion_comida_min": str(d.duracion_comida_min),
        "tolerancia_comida_min": str(d.tolerancia_comida_min),
        "minutos_entre_checadas": str(d.minutos_entre_checadas),
        "dudas_por_dia": str(d.dudas_por_dia),
        "festivos": [f.isoformat() for f in d.festivos],
        "motivo": MOTIVO,
        **extra,
    }


# --- Servicio --------------------------------------------------------------------------


def test_version_nueva_desde_hoy(jefe: User, hoy: date) -> None:
    d = replace(_actuales(hoy), tolerancia_entrada_min=10, festivos=(date(2026, 12, 25),))
    nueva = _guardar(d, jefe)
    assert reglas_vigentes(hoy).tolerancia_entrada_min == 10
    assert reglas_vigentes(hoy - timedelta(days=1)).tolerancia_entrada_min == 15
    assert not reglas_vigentes(hoy).es_dia_laboral(date(2026, 12, 25))
    b = Bitacora.objects.get(accion="REGLAS_NUEVA_VERSION")
    assert b.objeto_id == str(nueva.pk)
    assert b.detalle["cambios"] == ["Tolerancia de entrada", "Días festivos (descanso)"]
    assert MOTIVO not in str(b.detalle)
    assert (nueva.motivo, nueva.autor) == (MOTIVO, jefe)


def test_no_cambia_dias_pasados(jefe: User, hoy: date) -> None:
    d = replace(_actuales(hoy), vigente_desde=hoy - timedelta(days=1), tolerancia_entrada_min=5)
    with pytest.raises(DatosInvalidos, match="zona más adelantada") as ex:
        _guardar(d, jefe)
    assert ex.value.campo == "vigente_desde"
    with pytest.raises(DatosInvalidos, match="un año"):
        _guardar(replace(d, vigente_desde=hoy + timedelta(days=367)), jefe)
    assert ConfiguracionReglas.objects.count() == 1


def test_corregir_con_la_misma_fecha_vale_la_ultima(jefe: User, hoy: date) -> None:
    manana = hoy + timedelta(days=1)
    _guardar(replace(_actuales(manana), tolerancia_entrada_min=30), jefe)
    _guardar(replace(_actuales(manana), tolerancia_entrada_min=20), jefe, "Era veinte, no treinta")
    assert reglas_vigentes(manana).tolerancia_entrada_min == 20
    assert ConfiguracionReglas.objects.filter(vigente_desde=manana).count() == 2
    # El cálculo del día usa la misma.
    from asistencia.registros.calculo import _ReglasPorFecha

    porfecha = _ReglasPorFecha(ConfiguracionReglas.objects.order_by("vigente_desde", "creada_en"))
    reglas = porfecha.en(manana)
    assert reglas is not None and reglas.tolerancia_entrada_min == 20


def test_la_ultima_gana_aunque_el_reloj_se_atrase(
    jefe: User, hoy: date, monkeypatch: pytest.MonkeyPatch
) -> None:
    manana = hoy + timedelta(days=1)
    _guardar(replace(_actuales(manana), tolerancia_entrada_min=30), jefe)
    real = timezone.now
    with monkeypatch.context() as m:  # el reloj del servidor se atrasó 3 horas
        m.setattr(timezone, "now", lambda: real() - timedelta(hours=3))
        _guardar(replace(_actuales(manana), tolerancia_entrada_min=20), jefe, "Era veinte")
    assert reglas_vigentes(manana).tolerancia_entrada_min == 20


def test_sin_cambios_se_rechaza(jefe: User, hoy: date) -> None:
    with pytest.raises(DatosInvalidos, match="no cambia nada"):
        servicios.resumen(_actuales(hoy))
    with pytest.raises(DatosInvalidos, match="no cambia nada"):
        _guardar(_actuales(hoy), jefe)


def test_doble_envio(jefe: User, hoy: date) -> None:
    d = replace(_actuales(hoy), dudas_por_dia=5)
    antes = servicios.huella(hoy)
    servicios.guardar(d, antes, MOTIVO, jefe)
    with pytest.raises(servicios.ReglasYaGuardadas):
        servicios.guardar(d, antes, MOTIVO, jefe)
    assert ConfiguracionReglas.objects.count() == 2


def test_otro_administrador_en_medio(jefe: User, hoy: date) -> None:
    otro = User.objects.create_user(username="otro_admin", is_staff=True)
    antes = servicios.huella(hoy)
    servicios.guardar(replace(_actuales(hoy), dudas_por_dia=5), antes, MOTIVO, otro)
    with pytest.raises(DatosInvalidos, match="cambiaron mientras revisabas"):
        servicios.guardar(replace(_actuales(hoy), dudas_por_dia=7), antes, MOTIVO, jefe)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("tolerancia_entrada_min", 121),
        ("tolerancia_entrada_min", -1),
        ("dias_laborales", ()),
        ("dias_laborales", (7,)),
        ("duracion_comida_min", 0),
        ("duracion_comida_min", 241),
        ("minutos_entre_checadas", 61),
        ("dudas_por_dia", 21),
    ],
)
def test_fuera_de_rango(jefe: User, hoy: date, campo: str, valor: Any) -> None:
    with pytest.raises(DatosInvalidos) as ex:
        _guardar(replace(_actuales(hoy), **{campo: valor}), jefe)
    assert campo in ex.value.errores


def test_tolerancia_de_comida_menor_que_la_duracion(jefe: User, hoy: date) -> None:
    d = replace(_actuales(hoy), duracion_comida_min=30, tolerancia_comida_min=30)
    with pytest.raises(DatosInvalidos) as ex:
        _guardar(d, jefe)
    assert "tolerancia_comida_min" in ex.value.errores


def test_todos_los_errores_a_la_vez(jefe: User, hoy: date) -> None:
    d = replace(_actuales(hoy), tolerancia_entrada_min=500, dias_laborales=(), dudas_por_dia=99)
    with pytest.raises(DatosInvalidos) as ex:
        _guardar(d, jefe, motivo="12")
    assert {"tolerancia_entrada_min", "dias_laborales", "dudas_por_dia", "motivo"} <= set(
        ex.value.errores
    )


def test_festivos_repetidos_y_demasiados(jefe: User, hoy: date) -> None:
    navidad = date(2026, 12, 25)
    nueva = _guardar(replace(_actuales(hoy), festivos=(navidad, navidad)), jefe)
    assert nueva.festivos == [navidad]
    muchos = tuple(date(2027, 1, 1) + timedelta(days=i) for i in range(61))
    with pytest.raises(DatosInvalidos, match="60"):
        _guardar(replace(_actuales(hoy), festivos=muchos), jefe)


# --- Pantallas ---------------------------------------------------------------------------


def test_exige_administrador(hoy: date) -> None:
    anonimo = Client()
    for ruta in (LISTA, NUEVA):
        assert anonimo.get(ruta).status_code == 404
    datos = _post(replace(_actuales(hoy), dudas_por_dia=5), paso="guardar")
    assert anonimo.post(NUEVA, datos).status_code == 404
    assert ConfiguracionReglas.objects.count() == 1


def test_lista(cliente: Client) -> None:
    html = cliente.get(LISTA).content.decode()
    assert 'href="/panel/reglas/"' in html
    assert "Vigentes hoy" in html and "15 minutos" in html and "Lunes, Martes" in html
    assert "Valores iniciales" in html and "No hay cambios programados" in html


def test_flujo_revisar_confirmar_y_guardar(cliente: Client, jefe: User, hoy: date) -> None:
    html = cliente.get(NUEVA).content.decode()
    assert f'value="{hoy.isoformat()}"' in html and 'value="15"' in html
    d = replace(_actuales(hoy), tolerancia_entrada_min=10, dias_laborales=(0, 1, 2, 3, 4))
    r = cliente.post(NUEVA, _post(d, paso="revisar"))
    html = r.content.decode()
    assert r.status_code == 200 and "¿Guardar estas reglas?" in html
    assert "15 minutos" in html and "10 minutos" in html and "Sábado" in html
    assert ConfiguracionReglas.objects.count() == 1  # revisar no guarda
    version = servicios.huella(hoy)
    assert f'name="version" value="{version}"' in html
    # "Cambiar algo" regresa al formulario con lo escrito y sin errores.
    r = cliente.post(NUEVA, _post(d, paso="editar", version=version))
    html = r.content.decode()
    assert 'value="10"' in html and 'role="alert"' not in html
    r = cliente.post(NUEVA, _post(d, paso="guardar", version=version))
    assert (r.status_code, r["Location"]) == (302, LISTA)
    r = cliente.post(NUEVA, _post(d, paso="guardar", version=version))  # doble envío
    assert r.status_code == 302
    assert ConfiguracionReglas.objects.count() == 2
    html = cliente.get(LISTA).content.decode()
    assert "Reglas guardadas" in html and "ya estaban guardadas" in html
    assert reglas_vigentes(hoy).tolerancia_entrada_min == 10


def test_programada_aparece(cliente: Client, jefe: User, hoy: date) -> None:
    luego = hoy + timedelta(days=10)
    _guardar(replace(_actuales(luego), dudas_por_dia=5), jefe)
    html = cliente.get(LISTA).content.decode()
    assert f"Desde {luego:%d/%m/%Y}" in html and MOTIVO in html


def test_reemplazada_se_marca(cliente: Client, jefe: User, hoy: date) -> None:
    luego = hoy + timedelta(days=10)
    _guardar(replace(_actuales(luego), dudas_por_dia=5), jefe)
    d = replace(_actuales(luego), dudas_por_dia=6)
    r = cliente.post(NUEVA, _post(d, paso="revisar"))
    assert "esta la reemplaza" in r.content.decode()
    _guardar(d, jefe, "Eran seis")
    assert "Reemplazada" in cliente.get(LISTA).content.decode()


def test_agregar_y_quitar_festivos(cliente: Client, jefe: User, hoy: date) -> None:
    navidad, año_nuevo = date(2026, 12, 25), date(2027, 1, 1)
    _guardar(replace(_actuales(hoy), festivos=(navidad,)), jefe)
    html = cliente.get(NUEVA).content.decode()
    assert 'name="festivos" value="2026-12-25" checked' in html
    datos = _post(_actuales(hoy), paso="revisar", festivo_1=año_nuevo.isoformat())
    datos["festivos"] = []  # desmarcó Navidad
    html = cliente.post(NUEVA, datos).content.decode()
    assert "25/12/2026" in html and "01/01/2027" in html
    assert 'name="festivos" value="2027-01-01"' in html
    assert 'name="festivos" value="2026-12-25"' not in html


@pytest.mark.parametrize(
    "extra",
    [
        {"tolerancia_entrada_min": "abc"},
        {"tolerancia_entrada_min": "\uff11\uff10"},
        {"tolerancia_entrada_min": "\u0661\u0662"},
        {"tolerancia_entrada_min": "1e3"},
        {"tolerancia_entrada_min": ""},
        {"dias_laborales": ["9"]},
        {"dias_laborales": ["lunes"]},
        {"festivos": ["2026-02-30"]},
        {"festivos": ["<script>"]},
        {"festivo_1": "\uff12\uff10\uff12\uff16-12-25"},
        {"vigente_desde": "2026-13-01"},
        {"motivo": "123"},
    ],
)
def test_datos_raros(cliente: Client, hoy: date, extra: dict[str, Any]) -> None:
    d = replace(_actuales(hoy), dudas_por_dia=5)
    r = cliente.post(NUEVA, _post(d, paso="revisar", **extra))
    html = r.content.decode()
    assert r.status_code == 200 and 'role="alert"' in html and "<script>" not in html
    assert "¿Guardar estas reglas?" not in html
    assert ConfiguracionReglas.objects.count() == 1


def test_guardar_sin_pasar_por_revisar_tambien_valida(cliente: Client, hoy: date) -> None:
    d = replace(_actuales(hoy), vigente_desde=hoy - timedelta(days=3), dudas_por_dia=5)
    r = cliente.post(NUEVA, _post(d, paso="guardar", version="falsa"))
    assert r.status_code == 200 and 'role="alert"' in r.content.decode()
    assert ConfiguracionReglas.objects.count() == 1


def test_guardar_exige_csrf(jefe: User, hoy: date) -> None:
    c = cliente_verificado(jefe)
    c.handler.enforce_csrf_checks = True
    d = replace(_actuales(hoy), dudas_por_dia=5)
    assert c.post(NUEVA, _post(d, paso="guardar")).status_code == 403


def test_fechas_del_panel_solo_con_digitos_0_a_9() -> None:
    from asistencia.panel.formularios import VacacionesForm

    raro = "\uff12\uff10\uff12\uff16-12-01"
    form = VacacionesForm({"primer_dia": raro, "ultimo_dia": "2026-12-02"})
    assert not form.is_valid() and "primer_dia" in form.errors


def test_aviso_si_hay_una_version_programada_despues(
    cliente: Client, jefe: User, hoy: date
) -> None:
    luego = hoy + timedelta(days=10)
    _guardar(replace(_actuales(luego), dudas_por_dia=5), jefe)
    res = servicios.resumen(replace(_actuales(hoy), tolerancia_entrada_min=10))
    assert res.hasta == luego - timedelta(days=1)
    html = cliente.post(
        NUEVA, _post(replace(_actuales(hoy), tolerancia_entrada_min=10), paso="revisar")
    ).content.decode()
    assert "valen solo hasta el" in html and f"{res.hasta:%d/%m/%Y}" in html
    # Sin versiones después, no hay aviso.
    assert servicios.resumen(replace(_actuales(luego), dudas_por_dia=7)).hasta is None


def test_otro_programa_una_version_posterior_en_medio(jefe: User, hoy: date) -> None:
    otro = User.objects.create_user(username="otro_admin2", is_staff=True)
    d = replace(_actuales(hoy), tolerancia_entrada_min=10)
    vista = servicios.resumen(d).huella
    luego = hoy + timedelta(days=5)
    _guardar(replace(_actuales(luego), dudas_por_dia=5), otro)
    with pytest.raises(DatosInvalidos, match="cambiaron mientras revisabas"):
        servicios.guardar(d, vista, MOTIVO, jefe)


def test_cambiar_algo_conserva_festivos_desmarcados(cliente: Client, jefe: User, hoy: date) -> None:
    _guardar(replace(_actuales(hoy), festivos=(date(2026, 12, 25), date(2027, 1, 1))), jefe)
    datos = _post(_actuales(hoy), paso="editar")
    datos["festivos"] = ["2027-01-01"]  # desmarcó Navidad
    html = cliente.post(NUEVA, datos).content.decode()
    assert 'name="festivos" value="2026-12-25">' in html
    assert 'name="festivos" value="2027-01-01" checked' in html
