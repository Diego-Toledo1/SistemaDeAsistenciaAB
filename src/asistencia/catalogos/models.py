"""Catálogos: Zona → Ciudad → Servicio → Puesto, y las empresas (D-062, D-075).

La empresa es la que emplea a la persona (D-078): en un mismo servicio puede
haber personal de dos, por eso no cuelga de esta jerarquía. Los datos reales
todavía no llegan.
"""

from __future__ import annotations

from django.db import models

# Allowlist de zonas horarias IANA de México.
ZONAS_HORARIAS_MX = [
    ("America/Mexico_City", "Centro (Ciudad de México)"),
    ("America/Monterrey", "Centro (Monterrey)"),
    ("America/Merida", "Centro (Mérida)"),
    ("America/Bahia_Banderas", "Centro (Bahía de Banderas)"),
    ("America/Chihuahua", "Centro (Chihuahua)"),
    ("America/Matamoros", "Centro con horario de verano (Matamoros)"),
    ("America/Cancun", "Sureste (Quintana Roo)"),
    ("America/Mazatlan", "Pacífico (Sinaloa, Nayarit, BCS)"),
    ("America/Hermosillo", "Pacífico sin horario de verano (Sonora)"),
    ("America/Ciudad_Juarez", "Montaña con horario de verano (Ciudad Juárez)"),
    ("America/Ojinaga", "Centro con horario de verano (Ojinaga)"),
    ("America/Tijuana", "Noroeste con horario de verano (Baja California)"),
]


class Empresa(models.Model):
    nombre = models.CharField(max_length=150, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            # El nombre va en el título del celular; vacío, el celular no aceptaría la respuesta.
            models.CheckConstraint(
                condition=models.Q(nombre__regex=r"\S"), name="empresa_nombre_no_vacio"
            ),
        ]

    def __str__(self) -> str:
        return self.nombre


class Zona(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Ciudad(models.Model):
    zona = models.ForeignKey(Zona, on_delete=models.PROTECT, related_name="ciudades")
    nombre = models.CharField(max_length=100)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["zona__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["zona", "nombre"], name="ciudad_unica_por_zona")
        ]

    def __str__(self) -> str:
        return f"{self.nombre}, {self.zona}"


class Servicio(models.Model):
    ciudad = models.ForeignKey(Ciudad, on_delete=models.PROTECT, related_name="servicios")
    nombre = models.CharField(max_length=150)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["ciudad__zona__nombre", "ciudad__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["ciudad", "nombre"], name="servicio_unico_por_ciudad")
        ]

    def __str__(self) -> str:
        return f"{self.nombre} / {self.ciudad}"


class Puesto(models.Model):
    servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT, related_name="puestos")
    nombre = models.CharField(max_length=150)
    zona_horaria = models.CharField(max_length=40, choices=ZONAS_HORARIAS_MX)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["servicio", "nombre"], name="puesto_unico_por_servicio"
            ),
            models.CheckConstraint(
                condition=models.Q(zona_horaria__in=[z for z, _ in ZONAS_HORARIAS_MX]),
                name="puesto_zona_horaria_permitida",
            ),
        ]

    def __str__(self) -> str:
        return self.nombre
