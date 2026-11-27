"""Catálogos: Estado → Empresa → Servicio → Puesto (D-024, provisional).

La empresa todavía no entrega los catálogos ni la definición de "zona"; esta
estructura cambiará cuando lleguen.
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


class Estado(models.Model):
    clave = models.CharField(max_length=10, unique=True)
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Empresa(models.Model):
    nombre = models.CharField(max_length=150, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre


class Servicio(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="servicios")
    nombre = models.CharField(max_length=150)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["empresa__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(fields=["empresa", "nombre"], name="servicio_unico_por_empresa")
        ]

    def __str__(self) -> str:
        return f"{self.empresa} / {self.nombre}"


class Puesto(models.Model):
    estado = models.ForeignKey(Estado, on_delete=models.PROTECT, related_name="puestos")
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
