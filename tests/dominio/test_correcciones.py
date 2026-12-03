from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from asistencia.dominio.correcciones import (
    AccionCorreccion,
    ChecadaOriginal,
    CorreccionDato,
    aplicar_correcciones,
)
from asistencia.dominio.jornada import TipoChecada
from tests.dominio.conftest import CANCUN, CDMX, TIJUANA

E, SC = TipoChecada.ENTRADA, TipoChecada.SALIDA_COMIDA
LUNES = date(2026, 11, 23)
AJ, AG, AN = AccionCorreccion.AJUSTAR_HORA, AccionCorreccion.AGREGAR, AccionCorreccion.ANULAR


def en(h: int, m: int = 0, zona: ZoneInfo = CDMX, dia: date = LUNES) -> datetime:
    return datetime(dia.year, dia.month, dia.day, h, m, tzinfo=zona)


def cuando(n: int) -> datetime:
    return en(20) + timedelta(minutes=n)


ENTRADA = ChecadaOriginal("e", E, en(7), CDMX)


def test_sin_correcciones_conserva_zona_y_puesto() -> None:
    otra = ChecadaOriginal("x", E, en(8, zona=CANCUN), CANCUN, fuera_de_puesto=True)
    [c] = aplicar_correcciones([otra], [], CDMX)[LUNES]
    assert (c.zona, c.fuera_de_puesto, c.corregida) == (CANCUN, True, False)


def test_la_ultima_correccion_gana_sin_importar_el_orden_recibido() -> None:
    correcciones = [
        CorreccionDato(AJ, cuando(2), "e", instante=en(7, 20)),
        CorreccionDato(AJ, cuando(1), "e", instante=en(7, 10)),
    ]
    [c] = aplicar_correcciones([ENTRADA], correcciones, CDMX)[LUNES]
    assert (c.instante, c.corregida) == (en(7, 20), True)


def test_anular_quita_y_ya_no_se_ajusta() -> None:
    correcciones = [
        CorreccionDato(AN, cuando(1), "e"),
        CorreccionDato(AJ, cuando(2), "e", instante=en(7, 5)),
    ]
    assert aplicar_correcciones([ENTRADA], correcciones, CDMX) == {}


def test_agregar_usa_la_zona_del_puesto_y_sustituye_la_del_mismo_tipo() -> None:
    agregar = CorreccionDato(AG, cuando(1), tipo=E, instante=en(7, 3))
    [c] = aplicar_correcciones([ENTRADA], [agregar], CDMX)[LUNES]
    assert (c.instante, c.zona, c.corregida) == (en(7, 3), CDMX, True)
    otra = CorreccionDato(AG, cuando(1), tipo=SC, instante=en(12))
    assert len(aplicar_correcciones([ENTRADA], [otra], CDMX)[LUNES]) == 2


def test_correccion_de_otra_checada_se_ignora() -> None:
    correccion = CorreccionDato(AN, cuando(1), "no-existe")
    assert aplicar_correcciones([ENTRADA], [correccion], CDMX)[LUNES][0].instante == en(7)


def test_ajuste_que_cambia_de_dia_se_agrupa_en_el_nuevo() -> None:
    martes = LUNES + timedelta(days=1)
    ajuste = CorreccionDato(AJ, cuando(1), "e", instante=en(7, dia=martes))
    assert list(aplicar_correcciones([ENTRADA], [ajuste], CDMX)) == [martes]


def test_el_dia_sale_de_la_zona_de_cada_checada() -> None:
    noche = ChecadaOriginal("n", E, en(23, 30, zona=TIJUANA), TIJUANA)
    assert list(aplicar_correcciones([noche], [], CDMX)) == [LUNES]


def test_ajuste_posterior_a_un_agregado_gana() -> None:
    """Primero se agrega 08:00 para el lunes; después se ajusta la original a 07:30."""
    correcciones = [
        CorreccionDato(AG, cuando(1), tipo=E, instante=en(8)),
        CorreccionDato(AJ, cuando(2), "e", instante=en(7, 30)),
    ]
    [c] = aplicar_correcciones([ENTRADA], correcciones, CDMX)[LUNES]
    assert c.instante == en(7, 30)
    correcciones.append(CorreccionDato(AG, cuando(3), tipo=E, instante=en(7, 45)))
    [c] = aplicar_correcciones([ENTRADA], correcciones, CDMX)[LUNES]
    assert c.instante == en(7, 45)


def test_dos_originales_del_mismo_tipo_no_se_ocultan() -> None:
    """Un ajuste mueve la entrada del lunes al martes, que ya tenía la suya."""
    martes = LUNES + timedelta(days=1)
    del_martes = ChecadaOriginal("m", E, en(7, dia=martes), CDMX)
    ajuste = CorreccionDato(AJ, cuando(1), "e", instante=en(7, 5, dia=martes))
    assert len(aplicar_correcciones([ENTRADA, del_martes], [ajuste], CDMX)[martes]) == 2


def test_original_posterior_a_un_agregado_gana_y_se_marca() -> None:
    """El administrador agrega 07:00 (a las 06:30) y la persona checa a las 09:00."""
    agregar = CorreccionDato(AG, en(6, 30), tipo=E, instante=en(7))
    real = ChecadaOriginal("r", E, en(9), CDMX)
    [c] = aplicar_correcciones([real], [agregar], CDMX)[LUNES]
    assert (c.instante, c.sustituyo_otra) == (en(9), True)


def test_ninguna_sustitucion_es_silenciosa() -> None:
    """Martes: original 07:00 y agregada 06:50; luego un ajuste trae la del lunes a las 07:30."""
    martes = LUNES + timedelta(days=1)
    del_martes = ChecadaOriginal("m", E, en(7, dia=martes), CDMX)
    tarde = en(20, dia=martes)  # correcciones hechas el martes en la noche
    correcciones = [
        CorreccionDato(AG, tarde, tipo=E, instante=en(6, 50, dia=martes)),
        CorreccionDato(AJ, tarde + timedelta(minutes=1), "e", instante=en(7, 30, dia=martes)),
    ]
    [c] = aplicar_correcciones([ENTRADA, del_martes], correcciones, CDMX)[martes]
    assert (c.instante, c.sustituyo_otra) == (en(7, 30, dia=martes), True)
    # Si el ajuste fue antes de que checara el martes, queda la del martes, y marcada.
    temprano = [replace(x, creada_en=en(6, dia=martes)) for x in correcciones]
    [c] = aplicar_correcciones([ENTRADA, del_martes], temprano, CDMX)[martes]
    assert (c.instante, c.sustituyo_otra) == (en(7, dia=martes), True)


def test_sin_choque_no_se_marca() -> None:
    [c] = aplicar_correcciones([ENTRADA], [], CDMX)[LUNES]
    assert not c.sustituyo_otra


def test_registro_manual_con_su_zona_y_que_se_corrige() -> None:
    manual = CorreccionDato(
        AG,
        cuando(1),
        tipo=E,
        instante=en(6, zona=TIJUANA),
        id="m1",
        zona=TIJUANA,
        fuera_de_puesto=True,
    )
    [c] = aplicar_correcciones([], [manual], CDMX)[LUNES]
    assert (c.zona, c.fuera_de_puesto, c.corregida) == (TIJUANA, True, True)
    ajuste = CorreccionDato(AJ, cuando(2), "m1", instante=en(6, 30, zona=TIJUANA))
    [c] = aplicar_correcciones([], [manual, ajuste], CDMX)[LUNES]
    assert c.instante == en(6, 30, zona=TIJUANA)
    anulacion = CorreccionDato(AN, cuando(3), "m1")
    assert aplicar_correcciones([], [manual, anulacion], CDMX) == {}
