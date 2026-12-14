"""Formularios del panel (parte 5a). Validan forma y rango; las reglas van en los servicios."""

from __future__ import annotations

from datetime import date
from typing import Any

from django import forms

from asistencia.panel.consultas import PRIMERA_FECHA
from asistencia.personal.models import Genero, TipoEmpleado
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

    def to_python(self, value: Any) -> Any:
        # strptime acepta dígitos de otros alfabetos (ancho completo); aquí solo 0-9.
        if isinstance(value, str) and not value.strip().isascii():
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(value)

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


TIPOS = [
    ("ENTRADA", "Entrada"),
    ("SALIDA_COMIDA", "Salida a comer"),
    ("REGRESO_COMIDA", "Regreso de comer"),
    ("SALIDA", "Salida"),
]


class ManualForm(forms.Form):
    """Registro manual (D-067). El empleado se elige de la lista por su número."""

    empleado = forms.CharField(
        label="Empleado",
        max_length=400,
        error_messages={
            "required": "elige a la persona de la lista.",
            "max_length": "elige a la persona de la lista.",
        },
    )
    fecha = _Fecha(label="Fecha", error_messages={"required": "pon la fecha."})
    tipo = forms.ChoiceField(
        label="Tipo",
        choices=TIPOS,
        error_messages={"required": "elige el tipo.", "invalid_choice": "elige el tipo."},
    )
    hora = forms.TimeField(
        label="Hora",
        input_formats=["%H:%M"],
        error_messages={"required": "pon la hora.", "invalid": "la hora no es válida."},
    )
    puesto = forms.TypedChoiceField(
        label="Puesto",
        coerce=int,
        error_messages={
            "required": "elige el puesto.",
            "invalid_choice": "elige un puesto de la lista.",
        },
    )
    ubicacion = forms.CharField(
        label="Ubicación",
        max_length=300,
        error_messages={
            "required": "escribe la ubicación.",
            "max_length": "la ubicación debe tener a lo más 300 caracteres.",
        },
    )
    motivo = forms.CharField(
        label="Motivo",
        max_length=MOTIVO_MAXIMO,
        error_messages={
            "required": "explica el motivo.",
            "max_length": f"el motivo debe tener a lo más {MOTIVO_MAXIMO} caracteres.",
        },
    )

    def __init__(self, *args: Any, puestos: list[tuple[int, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        campo = self.fields["puesto"]
        if isinstance(campo, forms.ChoiceField):
            campo.choices = puestos


class _Nacimiento(forms.DateField):
    widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            input_formats=["%Y-%m-%d"],
            required=False,
            error_messages={"invalid": "la fecha no es válida."},
            **kwargs,
        )


class DatosForm(forms.Form):
    """Datos de la persona (parte 7b). Las reglas van en ``personal.empleados``."""

    nombre_completo = forms.CharField(
        label="Nombre completo",
        max_length=400,
        error_messages={
            "required": "escribe el nombre completo.",
            "max_length": "el nombre es demasiado largo.",
        },
    )
    tipo = forms.ChoiceField(
        label="Tipo",
        choices=TipoEmpleado.choices,
        error_messages={"required": "elige el tipo.", "invalid_choice": "elige el tipo."},
    )
    telefono = forms.CharField(
        label="Teléfono personal",
        required=False,
        max_length=30,
        error_messages={"max_length": "escribe los 10 dígitos, sin espacios."},
    )
    fecha_nacimiento = _Nacimiento(label="Fecha de nacimiento")
    genero = forms.ChoiceField(
        label="Género",
        choices=Genero.choices,
        initial=Genero.SIN_ESPECIFICAR,
        error_messages={"required": "elige una opción.", "invalid_choice": "elige una opción."},
    )


class AltaForm(DatosForm):
    empresa = forms.TypedChoiceField(
        label="Empresa",
        coerce=int,
        error_messages={"required": "elige la empresa.", "invalid_choice": "elige la empresa."},
    )
    puesto = forms.TypedChoiceField(
        label="Puesto",
        coerce=int,
        error_messages={"required": "elige el puesto.", "invalid_choice": "elige el puesto."},
    )
    horario = forms.TypedChoiceField(
        label="Horario",
        coerce=int,
        required=False,
        empty_value=None,
        error_messages={"invalid_choice": "elige un horario de la lista."},
    )
    fecha_alta = _Fecha(label="Fecha de ingreso", error_messages={"required": "pon la fecha."})

    def __init__(
        self,
        *args: Any,
        empresas: list[tuple[int, str]],
        puestos: list[tuple[int, str]],
        horarios: list[tuple[int, str]],
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["empresa"].choices = empresas  # type: ignore[attr-defined]
        self.fields["puesto"].choices = puestos  # type: ignore[attr-defined]
        self.fields["horario"].choices = [("", "Sin horario por ahora"), *horarios]  # type: ignore[attr-defined]


class _Motivo(forms.CharField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            label="Motivo",
            max_length=1000,
            error_messages={
                "required": "escribe el motivo.",
                "max_length": "el motivo es demasiado largo.",
            },
            **kwargs,
        )


class BajaForm(forms.Form):
    fecha = _Fecha(label="Último día de trabajo", error_messages={"required": "pon la fecha."})
    motivo = _Motivo()


class MotivoForm(forms.Form):
    motivo = _Motivo()


class IngresoForm(forms.Form):
    fecha = _Fecha(label="Fecha de ingreso correcta", error_messages={"required": "pon la fecha."})
    motivo = _Motivo()


class PuestoForm(forms.Form):
    puesto = forms.TypedChoiceField(
        label="Puesto nuevo",
        coerce=int,
        error_messages={"required": "elige el puesto.", "invalid_choice": "elige el puesto."},
    )
    desde = _Fecha(label="Desde", error_messages={"required": "pon la fecha."})
    motivo = _Motivo()

    def __init__(self, *args: Any, puestos: list[tuple[int, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["puesto"].choices = puestos  # type: ignore[attr-defined]


# --- Horarios (D-124) ---------------------------------------------------------------


class _Hora(forms.TimeField):
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("error_messages", {})
        kwargs["error_messages"].setdefault("invalid", "la hora no es válida.")
        super().__init__(input_formats=["%H:%M", "%H:%M:%S"], **kwargs)

    def to_python(self, value: Any) -> Any:
        # strptime acepta dígitos de otros alfabetos (ancho completo); aquí solo 0-9.
        if isinstance(value, str) and not value.strip().isascii():
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(value)


class HorarioForm(forms.Form):
    # El largo y las letras los revisa el servicio, para mostrar todos los errores.
    nombre = forms.CharField(
        label="Nombre", max_length=1000, error_messages={"required": "escribe el nombre."}
    )
    entrada = _Hora(label="Hora de entrada", error_messages={"required": "pon la hora de entrada."})
    salida = _Hora(label="Hora de salida", error_messages={"required": "pon la hora de salida."})


class AsignarHorarioForm(forms.Form):
    horario = forms.TypedChoiceField(
        label="Horario",
        coerce=int,
        error_messages={"required": "elige el horario.", "invalid_choice": "elige el horario."},
    )
    desde = _Fecha(label="Desde", error_messages={"required": "pon la fecha."})
    motivo = _Motivo()

    def __init__(self, *args: Any, horarios: list[tuple[int, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["horario"].choices = horarios  # type: ignore[attr-defined]


# --- Reglas (D-130) -----------------------------------------------------------------


class _Entero(forms.IntegerField):
    """Solo dígitos 0-9: ``int()`` también acepta dígitos de otros alfabetos."""

    def to_python(self, value: Any) -> Any:
        if isinstance(value, str) and value.strip() and not value.strip().isascii():
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(value)


def _minutos(etiqueta: str, requerido: str) -> _Entero:
    # Los rangos los revisa el servicio, para mostrar todos los errores juntos.
    return _Entero(
        label=etiqueta,
        min_value=0,
        max_value=10_000,
        error_messages={
            "required": requerido,
            "invalid": "escribe un número entero.",
            "min_value": "no puede ser negativo.",
            "max_value": "es demasiado grande.",
        },
    )


DIAS_SEMANA = [
    (0, "Lunes"),
    (1, "Martes"),
    (2, "Miércoles"),
    (3, "Jueves"),
    (4, "Viernes"),
    (5, "Sábado"),
    (6, "Domingo"),
]
NUEVOS_FESTIVOS = 3


class ReglasForm(forms.Form):
    vigente_desde = _Fecha(label="Desde", error_messages={"required": "pon la fecha."})
    tolerancia_entrada_min = _minutos("Tolerancia de entrada (minutos)", "pon la tolerancia.")
    dias_laborales = forms.TypedMultipleChoiceField(
        label="Días laborales",
        choices=DIAS_SEMANA,
        coerce=int,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": "elige días de la lista."},
    )
    duracion_comida_min = _minutos("Duración de la comida (minutos)", "pon la duración.")
    tolerancia_comida_min = _minutos("Tolerancia de la comida (minutos)", "pon la tolerancia.")
    minutos_entre_checadas = _minutos("Tiempo mínimo entre checadas (minutos)", "pon el tiempo.")
    dudas_por_dia = _minutos("Dudas por persona al día", "pon el número de dudas.")
    # Festivos que ya estaban: se quedan los marcados. Cualquier fecha válida.
    festivos = forms.MultipleChoiceField(label="Días festivos", required=False)
    festivo_1 = _Fecha(label="Agregar festivo", required=False)
    festivo_2 = _Fecha(label="Agregar otro", required=False)
    festivo_3 = _Fecha(label="Agregar otro", required=False)
    motivo = _Motivo(required=False)

    def __init__(self, *args: Any, existentes: list[str] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        datos = self.data.getlist("festivos") if hasattr(self.data, "getlist") else []
        valores = sorted({*(existentes or []), *datos})
        self.fields["festivos"].choices = [(v, v) for v in valores]  # type: ignore[attr-defined]

    def clean_festivos(self) -> list[Any]:
        salida = []
        for v in self.cleaned_data.get("festivos") or []:
            try:
                d = date.fromisoformat(v) if v.isascii() and len(v) == 10 else None
            except ValueError:
                d = None
            if d is None or not (d >= PRIMERA_FECHA and d.year <= ULTIMO_AÑO):
                raise forms.ValidationError("hay una fecha festiva que no es válida.")
            salida.append(d)
        return salida

    def todos_los_festivos(self) -> list[Any]:
        d = self.cleaned_data
        nuevos = [d.get(f"festivo_{i}") for i in range(1, NUEVOS_FESTIVOS + 1)]
        return [*d.get("festivos", []), *(f for f in nuevos if f)]
