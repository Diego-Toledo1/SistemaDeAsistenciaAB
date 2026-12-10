"""Limpieza periódica de lo que el segundo factor y los límites dejan atrás.

- Límites de intentos que ya no cuentan: sin bloqueo vigente y con todos sus
  intentos fuera de la ventana de su regla. Borrarlos no perdona nada.
- Apps del segundo factor que nunca se confirmaron, de hace más de un día.
- Sesiones vencidas (lo mismo que ``clearsessions`` de Django).

No toca la bitácora, los registros de asistencia ni nada de solo inserción.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models import Q

from asistencia.seguridad.models import AppCodigos, LimiteIntentos

APPS_PENDIENTES = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class Resultado:
    limites: int
    apps: int
    sesiones: int


def _limite_vencido(fila: LimiteIntentos, ahora: datetime) -> bool:
    if fila.bloqueado_hasta is not None and ahora < fila.bloqueado_hasta:
        return False
    regla = settings.LIMITES_INTENTOS.get(fila.ambito)
    if regla is None:  # un ámbito que ya no existe
        return True
    ventana = timedelta(minutes=regla["ventana_min"])
    return all(ahora >= m + ventana for m in fila.momentos)


def limpiar(ahora: datetime) -> Resultado:
    candidatos = [
        f.pk for f in LimiteIntentos.objects.all().iterator() if _limite_vencido(f, ahora)
    ]
    with transaction.atomic():
        # Se vuelve a comprobar con candado: un intento que llegó entre tanto la
        # tiene bloqueada (se salta) o ya la cambió (deja de estar vencida).
        vencidos = [
            f.pk
            for f in LimiteIntentos.objects.select_for_update(skip_locked=True).filter(
                pk__in=candidatos
            )
            if _limite_vencido(f, ahora)
        ]
        limites, _ = LimiteIntentos.objects.filter(pk__in=vencidos).delete()
    apps, _ = AppCodigos.objects.filter(
        Q(created_at__lt=ahora - APPS_PENDIENTES) | Q(created_at__isnull=True),
        confirmed=False,
    ).delete()
    sesiones, _ = Session.objects.filter(expire_date__lt=ahora).delete()
    return Resultado(limites, apps, sesiones)
