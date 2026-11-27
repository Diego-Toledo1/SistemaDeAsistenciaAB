from __future__ import annotations

import pytest

from asistencia.dominio.identificacion import LONGITUD_MAXIMA, normalizar_nombre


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
