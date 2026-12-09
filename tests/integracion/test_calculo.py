"""Cálculo de días para muchos empleados (parte 2): datos reales de la base."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext

from asistencia.catalogos.models import Empresa, Puesto
from asistencia.configuracion.models import ConfiguracionReglas
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.evaluacion import EstadoMomento, Incidencia, ResultadoDia
from asistencia.dominio.jornada import TipoChecada
from asistencia.personal.models import AsignacionHorario, Empleado, Horario
from asistencia.personal.servicios import cancelar_vacaciones, registrar_vacaciones
from asistencia.registros.calculo import (
    CHECADAS_REPETIDAS,
    SIN_HORARIO,
    SIN_REGLAS,
    DiaEmpleado,
    PeriodoInvalido,
    evaluar_periodo,
)
from asistencia.registros.models import Checada, Correccion

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

CANCUN = ZoneInfo("America/Cancun")
TIJUANA = ZoneInfo("America/Tijuana")
LUNES, MARTES, DOMINGO = date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 29)
DESPUES = datetime(2026, 12, 1, 12, tzinfo=UTC)


@pytest.fixture
def con_horario(empleado: Empleado, horario: Horario) -> Empleado:
    AsignacionHorario.objects.create(empleado=empleado, horario=horario, vigente_desde=LUNES)
    return Empleado.objects.select_related("puesto").get(pk=empleado.pk)


def _checar(
    e: Empleado,
    d: Dispositivo,
    tipo: str,
    fecha: date,
    h: int,
    m: int = 0,
    zona: ZoneInfo = CANCUN,
    puesto: Puesto | None = None,
) -> Checada:
    return Checada.objects.create(
        empleado=e,
        dispositivo=d,
        puesto=puesto or e.puesto,
        fuera_de_puesto=puesto is not None,
        zona_horaria=str(zona),
        tipo=tipo,
        registrada_en=datetime.combine(fecha, time(h, m), tzinfo=zona),
        fecha_local=fecha,
        id_solicitud=uuid.uuid4(),
    )


def _jornada(e: Empleado, d: Dispositivo, fecha: date, comida: int = 60) -> None:
    for tipo, h, m in [("ENTRADA", 7, 0), ("SALIDA_COMIDA", 12, 0), ("SALIDA", 15, 0)]:
        _checar(e, d, tipo, fecha, h, m)
    _checar(e, d, "REGRESO_COMIDA", fecha, 12 + comida // 60, comida % 60)


def _r(d: DiaEmpleado) -> ResultadoDia:
    assert d.resultado is not None, d.error
    return d.resultado


def _un_dia(e: Empleado, fecha: date, ahora: datetime = DESPUES) -> Any:
    return evaluar_periodo([e], fecha, fecha, ahora)[e.pk][0]


def test_semana_completa(con_horario: Empleado, dispositivo: Dispositivo) -> None:
    for i in range(6):
        _jornada(con_horario, dispositivo, LUNES + timedelta(days=i), comida=60 if i else 45)
    dias = evaluar_periodo([con_horario], LUNES, DOMINGO, DESPUES)[con_horario.pk]
    assert [d.fecha for d in dias] == [LUNES + timedelta(days=i) for i in range(7)]
    assert _r(dias[0]).incidencias == {Incidencia.COMIDA_CORTA}
    assert [d.estado for d in dias] == [EstadoMomento.TERMINO] * 6 + [EstadoMomento.DESCANSO]


def test_falta_y_estado_en_curso(con_horario: Empleado) -> None:
    assert _un_dia(con_horario, LUNES).estado is EstadoMomento.FALTA
    a_las_7 = datetime.combine(LUNES, time(7, 10), tzinfo=CANCUN)
    assert _un_dia(con_horario, LUNES, a_las_7).estado is EstadoMomento.POR_LLEGAR


def test_correcciones_se_aplican_sin_tocar_el_original(
    con_horario: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    entrada = _checar(con_horario, dispositivo, "ENTRADA", LUNES, 7, 40)
    assert Incidencia.RETARDO in _r(_un_dia(con_horario, LUNES)).incidencias
    Correccion.objects.create(
        accion="AJUSTAR_HORA",
        empleado=con_horario,
        checada=entrada,
        instante_corregido=datetime.combine(LUNES, time(7, 5), tzinfo=CANCUN),
        motivo="Ajuste de prueba",
        autor=admin,
    )
    dia = _un_dia(con_horario, LUNES)
    assert Incidencia.RETARDO not in _r(dia).incidencias
    assert _r(dia).checadas[0].corregida
    entrada.refresh_from_db()
    assert entrada.registrada_en == datetime.combine(LUNES, time(7, 40), tzinfo=CANCUN)
    Correccion.objects.create(
        accion="ANULAR", empleado=con_horario, checada=entrada, motivo="Anulación", autor=admin
    )
    assert _un_dia(con_horario, LUNES).estado is EstadoMomento.FALTA


def _manual(e: Empleado) -> dict[str, object]:
    return {
        "puesto": e.puesto,
        "zona_horaria": e.puesto.zona_horaria,
        "fuera_de_puesto": False,
        "ubicacion_texto": "Puesto ficticio",
    }


def test_registro_manual_cuenta(con_horario: Empleado, admin: User) -> None:
    Correccion.objects.create(
        accion="AGREGAR",
        empleado=con_horario,
        **_manual(con_horario),
        tipo="ENTRADA",
        instante_corregido=datetime.combine(LUNES, time(6, 58), tzinfo=CANCUN),
        motivo="Registro manual",
        autor=admin,
    )
    dia = _un_dia(con_horario, LUNES)
    assert dia.estado is EstadoMomento.SALIDA_FALTANTE
    assert _r(dia).asistio


def test_vacaciones(con_horario: Empleado, dispositivo: Dispositivo, admin: User) -> None:
    v = registrar_vacaciones(con_horario.pk, LUNES, MARTES, admin)
    _checar(con_horario, dispositivo, "ENTRADA", MARTES, 7)
    lunes, martes = evaluar_periodo([con_horario], LUNES, MARTES, DESPUES)[con_horario.pk]
    assert lunes.estado is EstadoMomento.VACACIONES
    assert _r(martes).incidencias == {Incidencia.CHECO_EN_VACACIONES}
    cancelar_vacaciones(v.pk, admin)
    assert _un_dia(con_horario, LUNES).estado is EstadoMomento.FALTA


def test_checada_en_otra_zona(con_horario: Empleado, dispositivo: Dispositivo) -> None:
    # Es de Cancún; el martes entra en un celular de Tijuana a las 07:30 de
    # allá (10:30 en Cancún). Se mide como lo vio: 30 min tarde, no 210.
    tijuana = Puesto.objects.create(
        servicio=con_horario.puesto.servicio, nombre="Tijuana", zona_horaria=str(TIJUANA)
    )
    _checar(con_horario, dispositivo, "ENTRADA", MARTES, 7, 30, TIJUANA, tijuana)
    # El lunes, la salida a las 23:30 de Tijuana (ya martes en Cancún) es del lunes.
    for tipo, h in [("ENTRADA", 7), ("SALIDA_COMIDA", 12), ("REGRESO_COMIDA", 13)]:
        _checar(con_horario, dispositivo, tipo, LUNES, h)
    _checar(con_horario, dispositivo, "SALIDA", LUNES, 23, 30, TIJUANA, tijuana)
    lunes, martes = evaluar_periodo([con_horario], LUNES, MARTES, DESPUES)[con_horario.pk]
    entrada = _r(martes).entrada
    assert entrada is not None and entrada.minutos_tarde == 30
    assert _r(martes).incidencias >= {Incidencia.RETARDO, Incidencia.FUERA_DE_PUESTO}
    assert lunes.estado is EstadoMomento.TERMINO


def test_sin_horario_o_sin_reglas_no_detiene_a_los_demas(
    con_horario: Empleado, empresa: Empresa
) -> None:
    sin = Empleado.objects.create(
        nombre_completo="Sin Horario",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=con_horario.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    antiguo = Empleado.objects.create(
        nombre_completo="Ingreso Antiguo",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=con_horario.puesto,
        fecha_alta=date(2025, 6, 1),
    )
    resultado = evaluar_periodo(
        Empleado.objects.select_related("puesto"), date(2025, 12, 31), LUNES, DESPUES
    )
    assert resultado[sin.pk][-1].error == SIN_HORARIO
    assert resultado[sin.pk][0].estado is EstadoMomento.NO_APLICA  # antes de su alta
    # Antes de la primera versión de las reglas (2026-01-01) no se puede evaluar.
    assert resultado[antiguo.pk][0].error == SIN_REGLAS
    assert resultado[con_horario.pk][-1].estado is EstadoMomento.FALTA


def test_cambio_de_reglas_no_altera_dias_anteriores(
    con_horario: Empleado, dispositivo: Dispositivo
) -> None:
    _checar(con_horario, dispositivo, "ENTRADA", LUNES, 7, 12)
    _checar(con_horario, dispositivo, "ENTRADA", MARTES, 7, 12)
    ConfiguracionReglas.objects.create(
        vigente_desde=MARTES,
        tolerancia_entrada_min=10,
        dias_laborales=[0, 1, 2, 3, 4, 5],
        regla_comida="B",
        duracion_comida_min=60,
        tolerancia_comida_min=0,
        minutos_entre_checadas=5,
        dudas_por_dia=3,
        motivo="Prueba",
    )
    lunes, martes = evaluar_periodo([con_horario], LUNES, MARTES, DESPUES)[con_horario.pk]
    assert Incidencia.RETARDO not in _r(lunes).incidencias
    assert Incidencia.RETARDO in _r(martes).incidencias


def test_consultas_constantes(
    con_horario: Empleado, dispositivo: Dispositivo, horario: Horario, admin: User
) -> None:
    def medir() -> int:
        with CaptureQueriesContext(connection) as q:
            evaluar_periodo(Empleado.objects.select_related("puesto"), LUNES, DOMINGO, DESPUES)
        return len(q.captured_queries)

    _jornada(con_horario, dispositivo, LUNES)
    uno = medir()
    for i in range(5):
        e = Empleado.objects.create(
            nombre_completo=f"Persona {i}",
            tipo="GUARDIA",
            empresa=con_horario.empresa,
            puesto=con_horario.puesto,
            fecha_alta=date(2026, 1, 1),
        )
        AsignacionHorario.objects.create(empleado=e, horario=horario, vigente_desde=LUNES)
        _jornada(e, dispositivo, MARTES)
        registrar_vacaciones(e.pk, DOMINGO, DOMINGO, admin)
    assert medir() == uno


@pytest.mark.parametrize(("desde", "hasta"), [(MARTES, LUNES), (LUNES, LUNES + timedelta(366))])
def test_periodo_invalido(con_horario: Empleado, desde: date, hasta: date) -> None:
    with pytest.raises(PeriodoInvalido):
        evaluar_periodo([con_horario], desde, hasta)


def test_sin_empleados() -> None:
    assert evaluar_periodo([], LUNES, LUNES) == {}


def test_cambio_de_horario_vale_desde_su_fecha(
    con_horario: Empleado, dispositivo: Dispositivo
) -> None:
    tarde = Horario.objects.create(nombre="Vespertino", hora_entrada=time(9), duracion_min=480)
    AsignacionHorario.objects.create(empleado=con_horario, horario=tarde, vigente_desde=MARTES)
    _checar(con_horario, dispositivo, "ENTRADA", LUNES, 8, 30)
    _checar(con_horario, dispositivo, "ENTRADA", MARTES, 8, 30)
    lunes, martes = evaluar_periodo([con_horario], LUNES, MARTES, DESPUES)[con_horario.pk]
    assert Incidencia.RETARDO in _r(lunes).incidencias  # 07:00 entonces
    assert Incidencia.RETARDO not in _r(martes).incidencias  # 09:00 desde el martes


def test_un_ajuste_en_conflicto_no_detiene_a_los_demas(
    con_horario: Empleado,
    empresa: Empresa,
    horario: Horario,
    dispositivo: Dispositivo,
    admin: User,
) -> None:
    lunes = _checar(con_horario, dispositivo, "ENTRADA", LUNES, 7)
    _checar(con_horario, dispositivo, "ENTRADA", MARTES, 7)
    Correccion.objects.create(
        accion="AJUSTAR_HORA",
        empleado=con_horario,
        checada=lunes,
        motivo="Error de captura",
        instante_corregido=datetime.combine(MARTES, time(7, 5), tzinfo=CANCUN),
        autor=admin,
    )
    otro = Empleado.objects.create(
        nombre_completo="Otra Persona",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=con_horario.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    AsignacionHorario.objects.create(empleado=otro, horario=horario, vigente_desde=LUNES)
    r = evaluar_periodo(Empleado.objects.select_related("puesto"), LUNES, MARTES, DESPUES)
    assert r[con_horario.pk][1].error == CHECADAS_REPETIDAS
    assert r[con_horario.pk][0].estado is EstadoMomento.FALTA
    assert [d.estado for d in r[otro.pk]] == [EstadoMomento.FALTA] * 2


def test_el_dia_no_depende_del_rango_consultado(
    con_horario: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    antes = _checar(con_horario, dispositivo, "ENTRADA", date(2026, 11, 18), 7)
    Correccion.objects.create(
        accion="AJUSTAR_HORA",
        empleado=con_horario,
        checada=antes,
        motivo="Día equivocado",
        instante_corregido=datetime.combine(LUNES, time(7, 5), tzinfo=CANCUN),
        autor=admin,
    )
    # El historial de horario es de solo inserción: el mismo horario desde antes.
    AsignacionHorario.objects.create(
        empleado=con_horario,
        horario=AsignacionHorario.objects.get(empleado=con_horario).horario,
        vigente_desde=date(2026, 11, 1),
    )
    solo = evaluar_periodo([con_horario], LUNES, LUNES, DESPUES)[con_horario.pk][0]
    amplio = evaluar_periodo([con_horario], date(2026, 11, 16), LUNES, DESPUES)[con_horario.pk][-1]
    assert solo.estado is amplio.estado is EstadoMomento.SALIDA_FALTANTE


def test_agregado_de_noche_en_el_ultimo_dia(con_horario: Empleado, admin: User) -> None:
    """21:00 de Cancún ya es el día siguiente en UTC: el margen lo incluye."""
    Correccion.objects.create(
        accion="AGREGAR",
        empleado=con_horario,
        **_manual(con_horario),
        tipo="ENTRADA",
        motivo="Registro manual",
        instante_corregido=datetime.combine(LUNES, time(21), tzinfo=CANCUN),
        autor=admin,
    )
    assert _un_dia(con_horario, LUNES).estado is EstadoMomento.SALIDA_FALTANTE


def test_consulta_de_correcciones_sin_lista_de_ids(
    con_horario: Empleado, dispositivo: Dispositivo
) -> None:
    for i in range(6):
        _jornada(con_horario, dispositivo, LUNES + timedelta(days=i))
    with CaptureQueriesContext(connection) as q:
        evaluar_periodo([con_horario], LUNES, DOMINGO, DESPUES)
    correcciones = [x["sql"] for x in q.captured_queries if "registros_correccion" in x["sql"]]
    ids = [str(pk).replace("-", "") for pk in Checada.objects.values_list("pk", flat=True)]
    # Con una lista literal de ids, la consulta crecería con cada checada.
    assert correcciones
    assert not any(i in s.replace("-", "") for s in correcciones for i in ids)


def test_checada_real_despues_de_un_registro_manual(
    con_horario: Empleado, dispositivo: Dispositivo, admin: User
) -> None:
    Correccion.objects.create(
        accion="AGREGAR",
        empleado=con_horario,
        **_manual(con_horario),
        tipo="ENTRADA",
        motivo="Registro manual",
        instante_corregido=datetime.combine(LUNES, time(7), tzinfo=CANCUN),
        autor=admin,
        creada_en=datetime.combine(LUNES, time(6, 30), tzinfo=CANCUN),
    )
    _checar(con_horario, dispositivo, "ENTRADA", LUNES, 9)
    r = _r(_un_dia(con_horario, LUNES))
    assert r.hora(TipoChecada.ENTRADA) == datetime.combine(LUNES, time(9), tzinfo=CANCUN)
    assert Incidencia.CHECADA_SUSTITUIDA in r.incidencias


def test_checada_fuera_del_periodo_sin_horario_ni_reglas(
    empleado: Empleado, dispositivo: Dispositivo
) -> None:
    empleado.fecha_alta = MARTES
    empleado.save()
    _checar(empleado, dispositivo, "ENTRADA", LUNES, 8)
    e = Empleado.objects.select_related("puesto").get(pk=empleado.pk)
    dia = _un_dia(e, LUNES)
    assert dia.error is None and dia.estado is EstadoMomento.NO_APLICA
    assert _r(dia).incidencias == {Incidencia.FUERA_DEL_PERIODO}


def test_correccion_con_empleado_equivocado_se_aplica_al_dueno(
    con_horario: Empleado, dispositivo: Dispositivo, empresa: Empresa, admin: User
) -> None:
    otro = Empleado.objects.create(
        nombre_completo="Otra Persona",
        tipo="GUARDIA",
        empresa=empresa,
        puesto=con_horario.puesto,
        fecha_alta=date(2026, 1, 1),
    )
    entrada = _checar(con_horario, dispositivo, "ENTRADA", LUNES, 7)
    Correccion.objects.create(
        accion="ANULAR", empleado=otro, checada=entrada, motivo="Mal capturada", autor=admin
    )
    assert _un_dia(con_horario, LUNES).estado is EstadoMomento.FALTA
