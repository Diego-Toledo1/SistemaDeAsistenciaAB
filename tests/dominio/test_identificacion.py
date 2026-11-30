from __future__ import annotations

import pytest

from asistencia.dominio.identificacion import (
    LONGITUD_MAXIMA,
    Candidato,
    Identificacion,
    ResultadoIdentificacion,
    normalizar_nombre,
    resolver_empleado,
)


@pytest.mark.parametrize(
    "escrito",
    [
        "Juan Pérez López",
        "juan perez lopez",
        "  JUAN   PÉREZ  LÓPEZ ",
        "perez lopez juan",
        "Pérez López, Juan",
        "Juan\tPérez\nLópez",
    ],
)
def test_variantes_del_mismo_nombre(escrito: str) -> None:
    assert normalizar_nombre(escrito) == "juan lopez perez"


def test_la_enie_no_se_confunde_con_n() -> None:
    assert normalizar_nombre("Ana Peña") != normalizar_nombre("Ana Pena")
    assert normalizar_nombre("ANA PEÑA") == normalizar_nombre("ana peña")


def test_dieresis_se_quita() -> None:
    assert normalizar_nombre("Güero Argüelles") == "arguelles guero"


def test_vacio_y_solo_signos() -> None:
    assert normalizar_nombre("") == ""
    assert normalizar_nombre(" .,- ") == ""


def test_texto_muy_largo_se_recorta() -> None:
    assert len(normalizar_nombre("a" * 10_000)) <= LONGITUD_MAXIMA


# --- Resolución de homónimos (D-029) ----------------------------------------

PUESTO_A, PUESTO_B = "puesto-a", "puesto-b"


def test_sin_candidatos_no_encontrado() -> None:
    r = resolver_empleado([], PUESTO_A)
    assert r == Identificacion(ResultadoIdentificacion.NO_ENCONTRADO)


def test_un_candidato_de_su_puesto() -> None:
    r = resolver_empleado([Candidato(1, PUESTO_A)], PUESTO_A)
    assert r == Identificacion(ResultadoIdentificacion.ENCONTRADO, 1)


def test_un_candidato_de_otro_puesto_tambien_se_encuentra() -> None:
    # D-028: puede checar en otro puesto; la incidencia se marca aparte.
    r = resolver_empleado([Candidato(1, PUESTO_B)], PUESTO_A)
    assert r == Identificacion(ResultadoIdentificacion.ENCONTRADO, 1)


def test_homonimos_se_desempatan_por_el_puesto_del_celular() -> None:
    candidatos = [Candidato(1, PUESTO_B), Candidato(2, PUESTO_A)]
    assert resolver_empleado(candidatos, PUESTO_A).empleado_id == 2
    assert resolver_empleado(candidatos, PUESTO_B).empleado_id == 1


def test_homonimos_del_mismo_puesto_no_se_registran() -> None:
    candidatos = [Candidato(1, PUESTO_A), Candidato(2, PUESTO_A)]
    r = resolver_empleado(candidatos, PUESTO_A)
    assert r == Identificacion(ResultadoIdentificacion.HOMONIMO)


def test_homonimos_de_otros_puestos_no_se_registran() -> None:
    candidatos = [Candidato(1, PUESTO_A), Candidato(2, PUESTO_B)]
    r = resolver_empleado(candidatos, "puesto-c")
    assert r == Identificacion(ResultadoIdentificacion.HOMONIMO)


def test_enie_en_dos_caracteres_es_la_misma() -> None:
    """Regresión: algunos teclados mandan la ñ como n + tilde combinante."""
    assert normalizar_nombre("Mun\u0303oz") == normalizar_nombre("Muñoz") == "muñoz"
