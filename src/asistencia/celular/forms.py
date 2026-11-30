from __future__ import annotations

from typing import Any

from django import forms


class ActivarForm(forms.Form):
    # Más largo que el código: se aceptan espacios y guiones.
    codigo = forms.CharField(
        label="Código de activación",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "campo",
                "autocomplete": "off",
                "autocapitalize": "characters",
                "spellcheck": "false",
            }
        ),
    )

    def __init__(self, *args: Any, con_error: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if con_error:
            self.fields["codigo"].widget.attrs |= {
                "aria-invalid": "true",
                "aria-describedby": "aviso",
            }
