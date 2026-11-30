from __future__ import annotations

from django import forms


class ActivarForm(forms.Form):
    # Más largo que el código: se aceptan espacios y guiones.
    codigo = forms.CharField(
        label="Código de activación",
        max_length=20,
        widget=forms.TextInput(
            attrs={"autocomplete": "off", "autocapitalize": "characters", "spellcheck": "false"}
        ),
    )
