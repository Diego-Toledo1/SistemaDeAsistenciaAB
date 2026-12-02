from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from asistencia.dominio.evaluacion import (
    Checada,
    ChecadaFueraDeDia,
    ChecadaRepetida,
    EstadoMomento,
    Horario,
    HorarioInvalido,
    Incidencia,
    ResultadoDia,
    SituacionDia,
    estado_momento,
    evaluar_comida,
    evaluar_dia,
    evaluar_entrada,
    porcentaje_asistencia,
)
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia, ReglasInvalidas
from asistencia.dominio.tiempo import InstanteSinZona
from tests.dominio.conftest import CANCUN, CDMX, TIJUANA

E, SC, RC, S = (
    TipoChecada.ENTRADA,
    TipoChecada.SALIDA_COMIDA,
    TipoChecada.REGRESO_COMIDA,
    TipoChecada.SALIDA,
)
SECUENCIA_DIA = (E, SC, RC, S)
LUNES = date(2026, 11, 23)
DOMINGO = date(2026, 11, 29)
ALTA = date(2026, 1, 1)


def en(fecha: date, h: int, m: int, s: int = 0, zona: ZoneInfo = CDMX) -> datetime:
    return datetime(fecha.year, fecha.month, fecha.day, h, m, s, tzinfo=zona)


def despues_de(fecha: date, zona: ZoneInfo = CDMX) -> datetime:
    return en(fecha + timedelta(days=1), 0, 0, zona=zona)


def dia_completo(fecha: date, zona: ZoneInfo = CDMX, comida_min: int = 60) -> list[Checada]:
    salida_comida = en(fecha, 12, 0, zona=zona)
    return [
        Checada(E, en(fecha, 7, 0, zona=zona)),
        Checada(SC, salida_comida),
        Checada(RC, salida_comida + timedelta(minutes=comida_min)),
        Checada(S, en(fecha, 15, 0, zona=zona)),
    ]


# --- Retardo: minuto 15 contra 16 -------------------------------------------


@pytest.mark.parametrize(
    ("hora", "minutos_tarde", "retardo"),
    [
        ((6, 45, 0), 0, False),  # temprano
        ((7, 0, 0), 0, False),
        ((7, 15, 0), 15, False),  # último minuto a tiempo
        ((7, 15, 59), 15, False),  # D-027: se trunca al minuto
        ((7, 16, 0), 16, True),  # primer minuto de retardo
        ((9, 30, 0), 150, True),
    ],
)
def test_tolerancia_de_entrada(
    reglas: ReglasAsistencia,
    horario_7: Horario,
    hora: tuple[int, int, int],
    minutos_tarde: int,
    retardo: bool,
) -> None:
    r = evaluar_entrada(en(LUNES, *hora), horario_7, CDMX, reglas)
    assert (r.minutos_tarde, r.retardo) == (minutos_tarde, retardo)


def test_tolerancia_es_configurable(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    sin_tolerancia = replace(reglas, tolerancia_entrada_min=0)
    assert evaluar_entrada(en(LUNES, 7, 0), horario_7, CDMX, sin_tolerancia).retardo is False
    assert evaluar_entrada(en(LUNES, 7, 1), horario_7, CDMX, sin_tolerancia).retardo is True


# --- Comida: 59 / 60 / 61 ---------------------------------------------------


@pytest.mark.parametrize(
    ("minutos", "incidencia"),
    [
        (59, Incidencia.COMIDA_CORTA),
        (60, None),
        (61, Incidencia.COMIDA_LARGA),
        (10, Incidencia.COMIDA_CORTA),
        (180, Incidencia.COMIDA_LARGA),
    ],
)
def test_comida_sin_tolerancia(
    reglas: ReglasAsistencia, minutos: int, incidencia: Incidencia | None
) -> None:
    salida = en(LUNES, 12, 0)
    duracion, inc = evaluar_comida(salida, salida + timedelta(minutes=minutos), CDMX, reglas)
    assert (duracion, inc) == (minutos, incidencia)


def test_comida_60_min_con_40_segundos_cuenta_como_60(reglas: ReglasAsistencia) -> None:
    duracion, inc = evaluar_comida(en(LUNES, 12, 0, 10), en(LUNES, 13, 0, 50), CDMX, reglas)
    assert (duracion, inc) == (60, None)


def test_comida_se_mide_como_el_reloj(reglas: ReglasAsistencia) -> None:
    """12:00:50 → 13:00:10 se ve como 12:00 → 13:00 en el reporte: 60 min."""
    duracion, inc = evaluar_comida(en(LUNES, 12, 0, 50), en(LUNES, 13, 0, 10), CDMX, reglas)
    assert (duracion, inc) == (60, None)


def test_tolerancia_de_comida_configurable(reglas: ReglasAsistencia) -> None:
    con_5 = replace(reglas, tolerancia_comida_min=5)
    salida = en(LUNES, 12, 0)
    for minutos, esperado in [
        (54, Incidencia.COMIDA_CORTA),
        (55, None),
        (65, None),
        (66, Incidencia.COMIDA_LARGA),
    ]:
        _, inc = evaluar_comida(salida, salida + timedelta(minutes=minutos), CDMX, con_5)
        assert inc == esperado, minutos


def test_comida_sin_marcar_y_sin_regreso(reglas: ReglasAsistencia) -> None:
    assert evaluar_comida(None, None, CDMX, reglas) == (None, Incidencia.COMIDA_SIN_MARCAR)
    assert evaluar_comida(en(LUNES, 12, 0), None, CDMX, reglas) == (
        None,
        Incidencia.COMIDA_SIN_REGRESO,
    )


# --- Día completo -------------------------------------------------------------


def test_dia_normal_sin_incidencias(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = evaluar_dia(
        LUNES, dia_completo(LUNES), horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES)
    )
    assert r.situacion == SituacionDia.CERRADO
    assert r.incidencias == frozenset()
    assert r.minutos_comida == 60


def test_falta_en_dia_laboral_cerrado(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = evaluar_dia(LUNES, [], horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES))
    assert r.incidencias == {Incidencia.FALTA}


def test_sin_entrada_pero_el_dia_sigue_no_es_falta(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    r = evaluar_dia(LUNES, [], horario_7, CDMX, reglas, ALTA, None, en(LUNES, 23, 59, 59))
    assert r.situacion == SituacionDia.EN_CURSO
    assert r.incidencias == frozenset()


def test_domingo_sin_checadas_es_descanso(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = evaluar_dia(DOMINGO, [], horario_7, CDMX, reglas, ALTA, None, despues_de(DOMINGO))
    assert r.situacion == SituacionDia.DESCANSO
    assert r.dia_laboral is False
    assert r.incidencias == frozenset()


def test_domingo_trabajado_no_genera_retardo(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    checadas = dia_completo(DOMINGO)
    checadas[0] = Checada(E, en(DOMINGO, 9, 0))
    r = evaluar_dia(DOMINGO, checadas, horario_7, CDMX, reglas, ALTA, None, despues_de(DOMINGO))
    assert r.entrada is None
    assert Incidencia.RETARDO not in r.incidencias


def test_checar_en_otro_puesto_es_incidencia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    checadas = dia_completo(LUNES)
    checadas[0] = replace(checadas[0], fuera_de_puesto=True)
    r = evaluar_dia(LUNES, checadas, horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES))
    assert r.incidencias == frozenset({Incidencia.FUERA_DE_PUESTO})


def test_jornada_en_su_puesto_sin_incidencia_de_puesto(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    r = evaluar_dia(
        LUNES, dia_completo(LUNES), horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES)
    )
    assert Incidencia.FUERA_DE_PUESTO not in r.incidencias


def test_dias_laborales_configurables(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    todos = replace(reglas, dias_laborales=frozenset(range(7)))
    r = evaluar_dia(DOMINGO, [], horario_7, CDMX, todos, ALTA, None, despues_de(DOMINGO))
    assert r.incidencias == {Incidencia.FALTA}


def test_festivo_configurado_no_es_falta(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    con_festivo = replace(reglas, festivos=frozenset({LUNES}))
    r = evaluar_dia(LUNES, [], horario_7, CDMX, con_festivo, ALTA, None, despues_de(LUNES))
    assert r.situacion == SituacionDia.DESCANSO


def test_retardo_y_comida_corta_en_el_mismo_dia(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    checadas = dia_completo(LUNES, comida_min=59)
    checadas[0] = Checada(E, en(LUNES, 7, 16))
    r = evaluar_dia(LUNES, checadas, horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES))
    assert r.incidencias == {Incidencia.RETARDO, Incidencia.COMIDA_CORTA}


def test_solo_entrada_al_cierre(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = evaluar_dia(
        LUNES, [Checada(E, en(LUNES, 7, 0))], horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES)
    )
    assert r.incidencias == {Incidencia.SALIDA_FALTANTE, Incidencia.COMIDA_SIN_MARCAR}


def test_en_comida_al_cierre(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    checadas = dia_completo(LUNES)[:2]
    r = evaluar_dia(LUNES, checadas, horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES))
    assert r.incidencias == {Incidencia.SALIDA_FALTANTE, Incidencia.COMIDA_SIN_REGRESO}


def test_dia_en_curso_no_marca_incidencias_pendientes(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    checadas = dia_completo(LUNES)[:2]
    r = evaluar_dia(LUNES, checadas, horario_7, CDMX, reglas, ALTA, None, en(LUNES, 12, 30))
    assert r.situacion == SituacionDia.EN_CURSO
    assert r.incidencias == frozenset()


def test_comida_corta_se_marca_aunque_el_dia_siga(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    checadas = dia_completo(LUNES, comida_min=30)[:3]
    r = evaluar_dia(LUNES, checadas, horario_7, CDMX, reglas, ALTA, None, en(LUNES, 13, 0))
    assert r.incidencias == {Incidencia.COMIDA_CORTA}


def test_antes_del_alta_y_despues_de_la_baja(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    antes = evaluar_dia(
        LUNES, [], horario_7, CDMX, reglas, LUNES + timedelta(days=1), None, despues_de(LUNES)
    )
    despues = evaluar_dia(
        LUNES, [], horario_7, CDMX, reglas, ALTA, LUNES - timedelta(days=1), despues_de(LUNES)
    )
    dia_baja = evaluar_dia(LUNES, [], horario_7, CDMX, reglas, ALTA, LUNES, despues_de(LUNES))
    assert antes.situacion == despues.situacion == SituacionDia.NO_APLICA
    assert dia_baja.incidencias == {Incidencia.FALTA}


def test_salida_sin_entrada_es_anomalia_y_no_detiene(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    """Antes lanzaba SecuenciaInvalida; el reporte debe marcarla, no detenerse."""
    r = evaluar_dia(
        LUNES,
        [Checada(S, en(LUNES, 15, 0))],
        horario_7,
        CDMX,
        reglas,
        ALTA,
        None,
        despues_de(LUNES),
    )
    assert r.incidencias == {Incidencia.SECUENCIA_INCOMPLETA, Incidencia.FALTA}
    # Sin entrada es falta, coherente con las incidencias y el porcentaje.
    assert estado_momento(r) is EstadoMomento.FALTA


def test_checadas_desordenadas_se_ordenan(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = evaluar_dia(
        LUNES,
        list(reversed(dia_completo(LUNES))),
        horario_7,
        CDMX,
        reglas,
        ALTA,
        None,
        despues_de(LUNES),
    )
    assert r.incidencias == frozenset()


# --- Zonas horarias ----------------------------------------------------------


def test_retardo_en_hora_local_del_puesto(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """07:10 en Cancún son 06:10 en CDMX; se evalúa en la hora de Cancún."""
    instante_utc = datetime(2026, 11, 23, 12, 10, tzinfo=UTC)  # 07:10 Cancún (UTC-5)
    assert evaluar_entrada(instante_utc, horario_7, CANCUN, reglas).retardo is False
    # El mismo instante en un puesto de CDMX (06:10) también es a tiempo, pero
    # 07:16 de CDMX (13:16 UTC) en Cancún ya son 08:16: retardo.
    instante2 = datetime(2026, 11, 23, 13, 16, tzinfo=UTC)
    assert evaluar_entrada(instante2, horario_7, CDMX, reglas).retardo is True
    assert evaluar_entrada(instante2, horario_7, CANCUN, reglas).minutos_tarde == 76


def test_dia_local_no_es_el_dia_utc(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """22:30 del 23 en Tijuana ya es el 24 en UTC y en CDMX (00:30)."""
    checada = Checada(E, datetime(2026, 11, 24, 6, 30, tzinfo=UTC))
    r = evaluar_dia(
        LUNES, [checada], horario_7, TIJUANA, reglas, ALTA, None, en(LUNES, 23, 0, zona=TIJUANA)
    )
    assert r.entrada is not None
    with pytest.raises(ChecadaFueraDeDia):
        evaluar_dia(LUNES, [checada], horario_7, CDMX, reglas, ALTA, None, despues_de(LUNES))


def test_cierre_del_dia_en_zona_del_puesto(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """A las 00:30 de CDMX todavía son las 22:30 en Tijuana: no hay falta aún."""
    ahora = datetime(2026, 11, 24, 0, 30, tzinfo=CDMX)
    assert evaluar_dia(LUNES, [], horario_7, CDMX, reglas, ALTA, None, ahora).incidencias == {
        Incidencia.FALTA
    }
    r = evaluar_dia(LUNES, [], horario_7, TIJUANA, reglas, ALTA, None, ahora)
    assert r.situacion == SituacionDia.EN_CURSO


def test_cambio_de_horario_en_tijuana_no_altera_retardo(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    """Tijuana cambia de horario (2026-03-08 y 2026-11-01); 07:16 local sigue siendo retardo."""
    for fecha in [date(2026, 3, 7), date(2026, 3, 9), date(2026, 10, 31), date(2026, 11, 2)]:
        r = evaluar_entrada(en(fecha, 7, 16, zona=TIJUANA), horario_7, TIJUANA, reglas)
        assert (r.minutos_tarde, r.retardo) == (16, True), fecha


def test_comida_cruzando_cambio_de_horario_se_mide_en_tiempo_real(
    reglas: ReglasAsistencia,
) -> None:
    """Domingo 2026-03-08, Tijuana adelanta el reloj a las 02:00 (borde teórico)."""
    salida = datetime(2026, 3, 8, 9, 30, tzinfo=UTC)  # 01:30 PST
    regreso = salida + timedelta(minutes=60)  # 03:30 PDT
    assert evaluar_comida(salida, regreso, TIJUANA, reglas) == (60, None)


def test_cambio_de_mes(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """El último día de noviembre en CDMX cierra a las 00:00 del 1 de diciembre local."""
    fin_mes = date(2026, 11, 30)
    checada = Checada(E, en(fin_mes, 23, 59))
    r = evaluar_dia(
        fin_mes, [checada], horario_7, CDMX, reglas, ALTA, None, en(date(2026, 12, 1), 0, 0)
    )
    assert r.situacion == SituacionDia.CERRADO
    assert Incidencia.RETARDO in r.incidencias
    with pytest.raises(ChecadaFueraDeDia):
        evaluar_dia(
            date(2026, 12, 1),
            [checada],
            horario_7,
            CDMX,
            reglas,
            ALTA,
            None,
            en(date(2026, 12, 2), 0, 0),
        )


def test_instante_sin_zona_se_rechaza(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    with pytest.raises(InstanteSinZona):
        evaluar_entrada(datetime(2026, 11, 23, 7, 0), horario_7, CDMX, reglas)  # noqa: DTZ001


# --- Validación de horario y reglas ----------------------------------------


def test_horario_no_puede_cruzar_medianoche() -> None:
    Horario(time(16, 0), 480)  # termina 24:00 exactas: válido
    with pytest.raises(HorarioInvalido):
        Horario(time(16, 1), 480)
    with pytest.raises(HorarioInvalido):
        Horario(time(22, 0), 480)


@pytest.mark.parametrize(
    "cambio",
    [
        {"tolerancia_entrada_min": -1},
        {"tolerancia_entrada_min": 121},
        {"dias_laborales": frozenset()},
        {"dias_laborales": frozenset({7})},
        {"duracion_comida_min": 0},
        {"tolerancia_comida_min": 60},
    ],
)
def test_reglas_invalidas(reglas: ReglasAsistencia, cambio: dict[str, object]) -> None:
    with pytest.raises(ReglasInvalidas):
        replace(reglas, **cambio)  # type: ignore[arg-type]


@pytest.mark.parametrize(("minutos", "valido"), [(-1, False), (0, True), (60, True), (61, False)])
def test_rango_del_tiempo_entre_checadas(
    reglas: ReglasAsistencia, minutos: int, valido: bool
) -> None:
    if valido:
        assert replace(reglas, minutos_entre_checadas=minutos)
    else:
        with pytest.raises(ReglasInvalidas):
            replace(reglas, minutos_entre_checadas=minutos)


# --- Parte 2: zonas por checada, anomalías, vacaciones y estado -------------


def _dia(
    checadas: list[Checada],
    reglas: ReglasAsistencia,
    horario: Horario,
    ahora: datetime,
    fecha: date = LUNES,
    zona: ZoneInfo = CDMX,
    vacaciones: bool = False,
) -> ResultadoDia:
    return evaluar_dia(fecha, checadas, horario, zona, reglas, ALTA, None, ahora, vacaciones)


def test_cada_checada_se_lee_en_su_zona(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """Persona de CDMX que checa en Cancún a las 08:10 de allá (07:10 de CDMX)."""
    entrada = Checada(E, en(LUNES, 8, 10, zona=CANCUN), fuera_de_puesto=True, zona=CANCUN)
    r = _dia([entrada], reglas, horario_7, en(LUNES, 9, 0))
    # Se mide como la vio en el celular: 08:10 contra las 07:00, retardo.
    assert r.entrada is not None and r.entrada.minutos_tarde == 70
    assert r.incidencias == {Incidencia.RETARDO, Incidencia.FUERA_DE_PUESTO}


def test_la_zona_de_la_checada_decide_su_dia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    """23:30 del lunes en Tijuana ya es martes en CDMX: pertenece al lunes."""
    c = Checada(S, en(LUNES, 23, 30, zona=TIJUANA), zona=TIJUANA)
    tipos = [E, SC, RC]
    previas = [Checada(t, en(LUNES, 7 + i, 0)) for i, t in enumerate(tipos)]
    r = _dia([*previas, c], reglas, horario_7, despues_de(LUNES + timedelta(days=1)))
    assert Incidencia.SALIDA_FALTANTE not in r.incidencias
    with pytest.raises(ChecadaFueraDeDia):
        _dia([c], reglas, horario_7, despues_de(LUNES), fecha=LUNES + timedelta(days=1))


def test_comida_entre_dos_zonas_se_mide_en_tiempo_real(reglas: ReglasAsistencia) -> None:
    """Sale a comer en CDMX a las 12:00 y regresa en Cancún a las 14:00 (13:00 de CDMX)."""
    salida, regreso = en(LUNES, 12, 0), en(LUNES, 14, 0, zona=CANCUN)
    assert evaluar_comida(salida, regreso, CDMX, reglas, CANCUN) == (60, None)


def test_reloj_atrasado_es_anomalia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    checadas = [Checada(E, en(LUNES, 7, 0)), Checada(SC, en(LUNES, 6, 50))]
    r = _dia(checadas, reglas, horario_7, en(LUNES, 8, 0))
    assert Incidencia.HORAS_DESORDENADAS in r.incidencias
    assert estado_momento(r) is EstadoMomento.EN_COMIDA


def test_hueco_tras_anular_es_anomalia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    sin_comida = [c for c in dia_completo(LUNES) if c.tipo is not SC]
    r = _dia(sin_comida, reglas, horario_7, despues_de(LUNES))
    assert Incidencia.SECUENCIA_INCOMPLETA in r.incidencias
    assert Incidencia.COMIDA_SIN_MARCAR in r.incidencias


def test_dos_checadas_del_mismo_tipo_se_rechazan(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    with pytest.raises(ChecadaRepetida):
        _dia(
            [Checada(E, en(LUNES, 7, 0)), Checada(E, en(LUNES, 7, 5))],
            reglas,
            horario_7,
            en(LUNES, 9, 0),
        )


def test_vacaciones_sin_checadas(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    r = _dia([], reglas, horario_7, despues_de(LUNES), vacaciones=True)
    assert (r.situacion, r.incidencias, r.esperado) == (SituacionDia.VACACIONES, frozenset(), False)
    assert estado_momento(r) is EstadoMomento.VACACIONES


def test_checar_en_vacaciones_es_incidencia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    tarde = [Checada(E, en(LUNES, 9, 0))]
    r = _dia(tarde, reglas, horario_7, despues_de(LUNES), vacaciones=True)
    assert r.incidencias == {Incidencia.CHECO_EN_VACACIONES}
    assert not r.esperado


@pytest.mark.parametrize(
    ("checadas", "ahora", "estado"),
    [
        ([], en(LUNES, 7, 15), EstadoMomento.POR_LLEGAR),
        ([], en(LUNES, 7, 16), EstadoMomento.SIN_ENTRADA),
        ([], despues_de(LUNES), EstadoMomento.FALTA),
        ([E], en(LUNES, 9, 0), EstadoMomento.PRESENTE),
        ([E, SC], en(LUNES, 12, 30), EstadoMomento.EN_COMIDA),
        ([E, SC, RC], en(LUNES, 14, 0), EstadoMomento.PRESENTE),
        ([E, SC, RC, S], en(LUNES, 16, 0), EstadoMomento.TERMINO),
        ([E, SC, RC], despues_de(LUNES), EstadoMomento.SALIDA_FALTANTE),
    ],
)
def test_estado_del_momento(
    reglas: ReglasAsistencia,
    horario_7: Horario,
    checadas: list[TipoChecada],
    ahora: datetime,
    estado: EstadoMomento,
) -> None:
    horas = dict(zip(SECUENCIA_DIA, dia_completo(LUNES), strict=True))
    r = _dia([horas[t] for t in checadas], reglas, horario_7, ahora)
    assert estado_momento(r) is estado


def test_estado_en_descanso_y_fuera_de_periodo(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    assert estado_momento(_dia([], reglas, horario_7, despues_de(DOMINGO), DOMINGO)) is (
        EstadoMomento.DESCANSO
    )
    fuera = evaluar_dia(
        LUNES, [], horario_7, CDMX, reglas, LUNES + timedelta(days=1), None, despues_de(LUNES)
    )
    assert estado_momento(fuera) is EstadoMomento.NO_APLICA


def test_porcentaje_solo_cuenta_a_quien_ya_debia_llegar(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    ahora = en(LUNES, 7, 30)
    llego = _dia([Checada(E, en(LUNES, 7, 0))], reglas, horario_7, ahora)
    no_llego = _dia([], reglas, horario_7, ahora)
    tarde = Horario(time(8, 0), 480)
    todavia_no = evaluar_dia(LUNES, [], tarde, CDMX, reglas, ALTA, None, ahora)
    vacaciones = _dia([], reglas, horario_7, ahora, vacaciones=True)
    descanso = _dia([], reglas, horario_7, despues_de(DOMINGO), DOMINGO)
    assert porcentaje_asistencia([llego, no_llego, todavia_no, vacaciones, descanso]) == 50.0
    assert porcentaje_asistencia([todavia_no, vacaciones]) is None
    assert porcentaje_asistencia([llego, llego, no_llego]) == 66.7


def test_temprano_antes_de_su_hora_cuenta_como_asistencia(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    """Quien llega antes de que le toque no entra al porcentaje hasta su hora."""
    r = _dia([Checada(E, en(LUNES, 6, 50))], reglas, horario_7, en(LUNES, 6, 55))
    assert not r.esperado and r.asistio
    assert estado_momento(r) is EstadoMomento.PRESENTE


# --- Revisión de la parte 2 --------------------------------------------------


@pytest.mark.parametrize(
    "tipos",
    [[SC], [E], [E, SC, RC]],
)
def test_vacaciones_con_checadas_parciales_siguen_siendo_vacaciones(
    reglas: ReglasAsistencia, horario_7: Horario, tipos: list[TipoChecada]
) -> None:
    horas = dict(zip(SECUENCIA_DIA, dia_completo(LUNES), strict=True))
    r = _dia([horas[t] for t in tipos], reglas, horario_7, despues_de(LUNES), vacaciones=True)
    assert estado_momento(r) is EstadoMomento.VACACIONES
    assert Incidencia.CHECO_EN_VACACIONES in r.incidencias
    assert not {Incidencia.FALTA, Incidencia.SALIDA_FALTANTE} & r.incidencias


@pytest.mark.parametrize("tipos", [[S], [E], [E, SC, RC, S]])
def test_checadas_fuera_del_periodo_no_son_falta_ni_retardo(
    reglas: ReglasAsistencia, horario_7: Horario, tipos: list[TipoChecada]
) -> None:
    horas = {
        E: Checada(E, en(LUNES, 8, 0)),
        SC: Checada(SC, en(LUNES, 12, 0)),
        RC: Checada(RC, en(LUNES, 13, 0)),
        S: Checada(S, en(LUNES, 15, 0)),
    }
    for alta, baja in [(ALTA, LUNES - timedelta(days=1)), (LUNES + timedelta(days=1), None)]:
        r = evaluar_dia(
            LUNES, [horas[t] for t in tipos], horario_7, CDMX, reglas, alta, baja, despues_de(LUNES)
        )
        assert r.incidencias - {Incidencia.SECUENCIA_INCOMPLETA} == {Incidencia.FUERA_DEL_PERIODO}
        assert estado_momento(r) is EstadoMomento.NO_APLICA
        assert not r.esperado


@pytest.mark.parametrize(
    ("ahora", "estado"),
    [((7, 15, 59), EstadoMomento.POR_LLEGAR), ((7, 16, 0), EstadoMomento.SIN_ENTRADA)],
)
def test_tolerancia_del_estado_por_minuto_de_reloj(
    reglas: ReglasAsistencia, horario_7: Horario, ahora: tuple[int, int, int], estado: EstadoMomento
) -> None:
    r = _dia([], reglas, horario_7, en(LUNES, *ahora))
    assert estado_momento(r) is estado
    assert r.esperado is (estado is EstadoMomento.SIN_ENTRADA)


def test_comida_con_regreso_antes_de_salir_no_da_duracion(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    checadas = [
        Checada(E, en(LUNES, 7, 0)),
        Checada(SC, en(LUNES, 12, 0)),
        Checada(RC, en(LUNES, 11, 30)),
    ]
    r = _dia(checadas, reglas, horario_7, en(LUNES, 13, 0))
    assert r.minutos_comida is None
    assert Incidencia.HORAS_DESORDENADAS in r.incidencias
    assert not {Incidencia.COMIDA_CORTA, Incidencia.COMIDA_LARGA} & r.incidencias


def test_checada_sustituida_es_anomalia(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    c = Checada(E, en(LUNES, 7, 0), corregida=True, sustituyo_otra=True)
    r = _dia([c], reglas, horario_7, en(LUNES, 9, 0))
    assert Incidencia.CHECADA_SUSTITUIDA in r.incidencias


def test_fuera_del_periodo_conserva_fuera_de_puesto(
    reglas: ReglasAsistencia, horario_7: Horario
) -> None:
    otra = Checada(E, en(LUNES, 8, 0), fuera_de_puesto=True)
    r = evaluar_dia(
        LUNES, [otra], horario_7, CDMX, reglas, ALTA, LUNES - timedelta(days=1), despues_de(LUNES)
    )
    assert r.incidencias == {Incidencia.FUERA_DEL_PERIODO, Incidencia.FUERA_DE_PUESTO}
