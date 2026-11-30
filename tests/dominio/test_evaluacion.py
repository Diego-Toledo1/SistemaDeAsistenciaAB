from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from asistencia.dominio.evaluacion import (
    Checada,
    ChecadaFueraDeDia,
    Horario,
    HorarioInvalido,
    Incidencia,
    SituacionDia,
    evaluar_comida,
    evaluar_dia,
    evaluar_entrada,
)
from asistencia.dominio.jornada import SecuenciaInvalida, TipoChecada
from asistencia.dominio.reglas import ReglasAsistencia, ReglasInvalidas
from asistencia.dominio.tiempo import InstanteSinZona
from tests.dominio.conftest import CANCUN, CDMX, TIJUANA

E, SC, RC, S = (
    TipoChecada.ENTRADA,
    TipoChecada.SALIDA_COMIDA,
    TipoChecada.REGRESO_COMIDA,
    TipoChecada.SALIDA,
)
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


def test_orden_de_las_checadas_se_valida(reglas: ReglasAsistencia, horario_7: Horario) -> None:
    with pytest.raises(SecuenciaInvalida):
        evaluar_dia(
            LUNES,
            [Checada(S, en(LUNES, 15, 0))],
            horario_7,
            CDMX,
            reglas,
            ALTA,
            None,
            despues_de(LUNES),
        )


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
