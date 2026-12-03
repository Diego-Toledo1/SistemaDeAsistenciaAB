"""Formularios del panel (parte 5a). Validan forma y rango; las reglas van en los servicios."""

from __future__ import annotations

from typing import Any

from django import forms

from asistencia.panel.consultas import PRIMERA_FECHA
from asistencia.registros.correcciones import MOTIVO_MAXIMO
from asistencia.registros.models import AccionCorreccion

# Ningún dato del panel va más allá de este año: evita fechas absurdas.
ULTIMO_AÑO = 2100


class _Fecha(forms.DateField):
    widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("error_messages", {})
        kwargs["error_messages"].setdefault("invalid", "la fecha no es válida.")
        super().__init__(input_formats=["%Y-%m-%d"], **kwargs)

    def validate(self, value: Any) -> None:
        super().validate(value)
        if value and not (value >= PRIMERA_FECHA and value.year <= ULTIMO_AÑO):
            raise forms.ValidationError("la fecha está fuera del rango permitido.")


class VacacionesForm(forms.Form):
    primer_dia = _Fecha(label="Primer día", error_messages={"required": "pon el primer día."})
    ultimo_dia = _Fecha(label="Último día", error_messages={"required": "pon el último día."})

    def clean(self) -> dict[str, Any]:
        datos = super().clean() or {}
        a, b = datos.get("primer_dia"), datos.get("ultimo_dia")
        if a and b and b < a:
            self.add_error("ultimo_dia", "debe ser igual o posterior al primer día.")
        return datos


ACCIONES = [
    (AccionCorreccion.AJUSTAR_HORA.value, "Ajustar la hora"),
    (AccionCorreccion.ANULAR.value, "Anular"),
]


class CorreccionForm(forms.Form):
    checada = forms.ChoiceField(
        label="Checada",
        widget=forms.RadioSelect,
        error_messages={
            "required": "elige la checada.",
            "invalid_choice": "elige una de las checadas de la lista.",
        },
    )
    accion = forms.ChoiceField(
        label="Corrección",
        choices=ACCIONES,
        widget=forms.RadioSelect,
        error_messages={
            "required": "elige ajustar o anular.",
            "invalid_choice": "elige ajustar o anular.",
        },
    )
    hora = forms.TimeField(
        label="Hora correcta (al ajustar)",
        required=False,
        input_formats=["%H:%M"],
        error_messages={"invalid": "la hora no es válida."},
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
    )
    motivo = forms.CharField(
        label="Motivo",
        max_length=MOTIVO_MAXIMO,
        widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={
            "required": "explica el motivo.",
            "max_length": f"el motivo debe tener a lo más {MOTIVO_MAXIMO} caracteres.",
        },
    )

    def __init__(self, *args: Any, checadas: list[tuple[str, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        campo = self.fields["checada"]
        if isinstance(campo, forms.ChoiceField):
            campo.choices = checadas

    def clean(self) -> dict[str, Any]:
        datos = super().clean() or {}
        if datos.get("accion") == AccionCorreccion.AJUSTAR_HORA and not datos.get("hora"):
            self.add_error("hora", "pon la hora correcta.")
        return datos
