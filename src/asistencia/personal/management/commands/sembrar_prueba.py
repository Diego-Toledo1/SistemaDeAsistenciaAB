"""Datos inventados para ver el panel en desarrollo (D-052, D-057).

Solo corre con ``DATOS_DE_PRUEBA`` y ``DEBUG`` (desarrollo) y en una base sin
catálogos ni personal: las checadas no se pueden borrar después.
"""

from __future__ import annotations

import hashlib
import random
import secrets
import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona
from asistencia.dispositivos.models import Dispositivo
from asistencia.dominio.jornada import TipoChecada
from asistencia.dominio.tiempo import fecha_local
from asistencia.personal.models import AsignacionHorario, Empleado, Genero, Horario
from asistencia.personal.servicios import registrar_vacaciones
from asistencia.registros.models import Checada

EMPRESAS = ["A&B", "Shalom", "Zabdi"]
# La última zona está en otro huso, para probar los cálculos.
ZONAS = {
    "Morelos": ("America/Mexico_City", ["Cuernavaca", "Cuautla"]),
    "Puebla": ("America/Mexico_City", ["Puebla"]),
    "Quintana Roo": ("America/Cancun", ["Cancún"]),
}
SERVICIOS = ["Oficinas Demo", "Plaza Demo"]
MUJERES = ["Amparo", "Beatriz", "Consuelo", "Delfina", "Elvira", "Graciela"]
HOMBRES = ["Aurelio", "Baltasar", "Cipriano", "Donato", "Eliseo", "Fermín"]
APELLIDOS = ["Ficticio", "Muestra", "Ejemplo", "Prueba", "Modelo", "Ensayo", "Boceto", "Supuesto"]


class Command(BaseCommand):
    help = "Llena una base de desarrollo vacía con datos inventados."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--empleados", type=int, default=64)
        parser.add_argument("--dias", type=int, default=30)

    @transaction.atomic
    def handle(self, *args: Any, **opciones: Any) -> None:
        if not (getattr(settings, "DATOS_DE_PRUEBA", False) and settings.DEBUG):
            raise CommandError("Solo se permite en desarrollo.")
        n, dias = opciones["empleados"], opciones["dias"]
        if not 1 <= n <= 1000 or not 1 <= dias <= 120:
            raise CommandError("Usa de 1 a 1000 empleados y de 1 a 120 días.")
        for modelo in (Empresa, Zona, Horario, Dispositivo, Empleado):
            if modelo._default_manager.exists():
                raise CommandError("La base ya tiene datos: no se sembró nada.")
        azar = random.Random(2026)  # noqa: S311 (datos inventados, siempre iguales)
        ahora = timezone.now()
        autor, _ = User.objects.get_or_create(
            username="datos_de_prueba", defaults={"is_active": False, "password": "!"}
        )
        empresas = [Empresa.objects.create(nombre=x) for x in EMPRESAS]
        puestos = self._catalogos()
        celulares = {p.pk: self._celular(p, ahora) for p in puestos}
        horarios = [
            Horario.objects.create(nombre=f"Entrada {h}:00", hora_entrada=time(h), duracion_min=480)
            for h in (5, 7, 8, 14)
        ]
        ingreso = fecha_local(ahora, ZoneInfo("America/Mexico_City")) - timedelta(days=dias + 60)
        checadas: list[Checada] = []
        total = 0
        for i in range(n):
            # Cada lugar con dos empresas, para ver el caso de D-078.
            empresa = empresas[(i % len(puestos) + i // len(puestos) % 2) % 3]
            empleado = self._empleado(azar, empresa, puestos[i % len(puestos)], ingreso)
            horario = azar.choice(horarios)
            AsignacionHorario.objects.create(
                empleado=empleado, horario=horario, vigente_desde=ingreso, autor=autor
            )
            hoy = fecha_local(ahora, ZoneInfo(empleado.puesto.zona_horaria))
            libres: set[date] = set()
            if i % 20 == 5:
                v = registrar_vacaciones(
                    empleado.pk, hoy - timedelta(days=2), hoy + timedelta(days=5), autor
                )
                libres = {v.primer_dia + timedelta(days=d) for d in range(8)}
            for d in range(dias, -1, -1):
                dia = hoy - timedelta(days=d)
                if dia.weekday() != 6 and dia not in libres:
                    celular = celulares[empleado.puesto_id]
                    checadas += self._dia(azar, empleado, celular, horario, dia, ahora)
            if len(checadas) >= 5000:  # por lotes, para no llenar la memoria
                total += len(Checada.objects.bulk_create(checadas))
                checadas = []
        total += len(Checada.objects.bulk_create(checadas))
        self.stdout.write(f"Datos inventados: {n} empleados y {total} checadas.")

    def _catalogos(self) -> list[Puesto]:
        puestos = []
        for nombre, (huso, ciudades) in ZONAS.items():
            zona = Zona.objects.create(nombre=nombre)
            for c in ciudades:
                ciudad = Ciudad.objects.create(zona=zona, nombre=c)
                for s in SERVICIOS:
                    servicio = Servicio.objects.create(ciudad=ciudad, nombre=s)
                    puestos += [
                        Puesto.objects.create(servicio=servicio, nombre=p, zona_horaria=huso)
                        for p in ("Acceso principal", "Interior")
                    ]
        return puestos

    def _celular(self, puesto: Puesto, ahora: datetime) -> Dispositivo:
        # Nadie conoce el token: este celular no sirve para entrar.
        token = secrets.token_bytes(32)
        return Dispositivo.objects.create(
            puesto=puesto,
            nombre="Celular de prueba",
            token_hash=hashlib.sha256(token).hexdigest(),
            activado_en=ahora,
        )

    def _empleado(
        self, azar: random.Random, empresa: Empresa, puesto: Puesto, ingreso: date
    ) -> Empleado:
        mujer = azar.random() < 0.4
        nombre = azar.choice(MUJERES if mujer else HOMBRES)
        return Empleado.objects.create(
            nombre_completo=f"{nombre} {azar.choice(APELLIDOS)} {azar.choice(APELLIDOS)}",
            tipo="GUARDIA" if azar.random() < 0.7 else "LIMPIEZA",
            empresa=empresa,
            puesto=puesto,
            telefono=f"000{azar.randrange(10**7):07d}",
            fecha_nacimiento=date(azar.randrange(1957, 2002), azar.randrange(1, 13), 15),
            genero=Genero.MUJER if mujer else Genero.HOMBRE,
            fecha_alta=ingreso,
        )

    def _dia(
        self,
        azar: random.Random,
        empleado: Empleado,
        celular: Dispositivo,
        horario: Horario,
        dia: date,
        ahora: datetime,
    ) -> list[Checada]:
        if azar.random() < 0.04:  # falta
            return []
        huso = empleado.puesto.zona_horaria
        base = datetime.combine(dia, horario.hora_entrada, tzinfo=ZoneInfo(huso))
        entrada = azar.randrange(16, 45) if azar.random() < 0.08 else azar.randrange(-12, 10)
        comer = 240 + azar.randrange(60)
        comida = 60 if azar.random() < 0.9 else azar.choice([45, 52, 66, 75])
        minutos = {
            TipoChecada.ENTRADA: entrada,
            TipoChecada.SALIDA_COMIDA: comer,
            TipoChecada.REGRESO_COMIDA: comer + comida,
        }
        if azar.random() > 0.02:  # si no, salida faltante
            minutos[TipoChecada.SALIDA] = 480 + azar.randrange(10)
        checadas = []
        for tipo, m in minutos.items():
            instante = base.astimezone(UTC) + timedelta(minutes=m)
            if instante <= ahora:
                checadas.append(
                    Checada(
                        empleado=empleado,
                        dispositivo=celular,
                        puesto_id=empleado.puesto_id,
                        fuera_de_puesto=False,
                        zona_horaria=huso,
                        tipo=tipo.value,
                        registrada_en=instante,
                        fecha_local=dia,
                        id_solicitud=uuid.uuid4(),
                    )
                )
        return checadas
