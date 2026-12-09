"""Sesión de administrador verificada y datos para la prueba de navegador del panel.

Solo en la base temporal de navegador. Imprime la llave de la sesión. Los
empleados del panel van en un servicio aparte, para no tocar a los que usa la
prueba del celular.
"""

import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import django

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.contrib.sessions.backends.db import SessionStore  # noqa: E402
from django.utils import timezone  # noqa: E402
from django_otp import DEVICE_ID_SESSION_KEY  # noqa: E402
from django_otp.plugins.otp_totp.models import TOTPDevice  # noqa: E402

from asistencia.catalogos.models import Ciudad, Empresa, Puesto, Servicio, Zona  # noqa: E402
from asistencia.dispositivos.models import Dispositivo  # noqa: E402
from asistencia.dominio.tiempo import fecha_local  # noqa: E402
from asistencia.personal.models import AsignacionHorario, Empleado, Horario  # noqa: E402
from asistencia.personal.servicios import registrar_vacaciones  # noqa: E402
from asistencia.registros.models import Checada, MensajeDuda  # noqa: E402

if not str(settings.DATABASES["default"]["NAME"]).endswith("_navegador"):
    raise SystemExit("Solo en la base temporal de navegador.")

usuario = User.objects.create_user("admin_navegador", is_staff=True)
app = TOTPDevice.objects.create(user=usuario, name="app", confirmed=True)
# Otro administrador, para la pantalla de Administradores (se puede desactivar).
User.objects.create_user("supervisora_panel", is_staff=True)

# Datos del panel: dos zonas (una en otro huso) y una semana de checadas.
ahora = timezone.now()
empresa = Empresa.objects.create(nombre="Empresa del panel")
horario = Horario.objects.create(nombre="Panel 7", hora_entrada=time(7), duracion_min=480)
celular = Dispositivo.objects.create(
    puesto=Puesto.objects.create(
        servicio=Servicio.objects.create(
            ciudad=Ciudad.objects.create(
                zona=Zona.objects.create(nombre="Zona panel centro"), nombre="Ciudad centro"
            ),
            nombre="Servicio panel",
        ),
        nombre="Acceso",
        zona_horaria="America/Mexico_City",
    ),
    nombre="Celular del panel",
    token_hash=uuid.uuid4().hex * 2,
    activado_en=ahora,
)
otro_puesto = Puesto.objects.create(
    servicio=Servicio.objects.create(
        ciudad=Ciudad.objects.create(
            zona=Zona.objects.create(nombre="Zona panel sureste"), nombre="Ciudad sureste"
        ),
        nombre="Servicio sureste con un nombre bastante largo",
    ),
    nombre="Interior",
    zona_horaria="America/Cancun",
)
celulares = {
    celular.puesto.pk: celular,
    otro_puesto.pk: Dispositivo.objects.create(
        puesto=otro_puesto,
        nombre="Celular sureste",
        token_hash=uuid.uuid4().hex * 2,
        activado_en=ahora,
    ),
}
nombres = [
    "Amparo Panel Ficticia",
    "Baltasar Panel Ficticio",
    "Consuelo Panel Ficticia de la Concepción Hernández-Villaseñor",
    "Donato Panel Ficticio",
    "Elvira Panel Ficticia",
    "Fermín Panel Ficticio",
]
for i, nombre in enumerate(nombres):
    puesto = celular.puesto if i % 2 == 0 else otro_puesto
    zona = ZoneInfo(puesto.zona_horaria)
    hoy = fecha_local(ahora, zona)
    alta = hoy - timedelta(days=40)
    e = Empleado.objects.create(
        nombre_completo=nombre,
        tipo="GUARDIA" if i % 3 else "LIMPIEZA",
        empresa=empresa,
        puesto=puesto,
        fecha_alta=alta,
        telefono="0001234567",
    )
    if i == 5:
        continue  # sin horario: su día sale como "No se pudo calcular"
    AsignacionHorario.objects.create(empleado=e, horario=horario, vigente_desde=alta)
    if i == 4:
        registrar_vacaciones(e.pk, hoy - timedelta(days=2), hoy + timedelta(days=3), usuario)
        continue
    for atras in range(14, 0, -1):
        dia = hoy - timedelta(days=atras)
        if dia.weekday() == 6 or (i == 1 and atras % 4 == 0):
            continue  # domingo, o una falta
        tarde = 22 if (i + atras) % 5 == 0 else 0
        marcas = [("ENTRADA", 7, tarde), ("SALIDA_COMIDA", 12, 0), ("REGRESO_COMIDA", 13, 0)]
        if not (i == 3 and atras == 1):
            marcas.append(("SALIDA", 15, 0))
        for tipo, h, m in marcas:
            Checada.objects.create(
                empleado=e,
                dispositivo=celulares[puesto.pk],
                puesto=puesto,
                fuera_de_puesto=False,
                zona_horaria=str(zona),
                tipo=tipo,
                registrada_en=datetime.combine(dia, time(h, m), tzinfo=zona).astimezone(UTC),
                fecha_local=dia,
                id_solicitud=uuid.uuid4(),
            )

# Dudas desde el celular (parte 6c): una larga, para el diseño, y una corta.
for nombre, texto in (
    (
        nombres[2],
        "No llegó mi relevo y ya pasó mi hora de salida, el supervisor no contesta"
        " y no sé si me puedo ir o si tengo que esperar a que llegue alguien más",
    ),
    (nombres[0], "Se me olvidó el gafete"),
):
    e = Empleado.objects.get(nombre_completo=nombre)
    MensajeDuda.objects.create(
        empleado=e,
        dispositivo=celulares[e.puesto_id],
        puesto=e.puesto,
        zona_horaria=e.puesto.zona_horaria,
        enviado_en=ahora,
        fecha_local=fecha_local(ahora, ZoneInfo(e.puesto.zona_horaria)),
        texto=texto,
        id_solicitud=uuid.uuid4(),
    )

sesion = SessionStore()
sesion[SESSION_KEY] = str(usuario.pk)
sesion[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
sesion[HASH_SESSION_KEY] = usuario.get_session_auth_hash()
sesion[DEVICE_ID_SESSION_KEY] = app.persistent_id
sesion.create()
amparo = Empleado.objects.get(nombre_completo=nombres[0])
# Un día con checadas de Amparo, para la pantalla de corregir (parte 5a).
con_checadas = Checada.objects.filter(empleado=amparo).latest("fecha_local").fecha_local
print(f"{sesion.session_key} {amparo.pk} {con_checadas.isoformat()}")
