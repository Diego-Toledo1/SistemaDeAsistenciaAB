"""Sesión de administrador verificada para la prueba de navegador del panel.

Solo en la base temporal de navegador. Imprime la llave de la sesión.
"""

import django

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.contrib.sessions.backends.db import SessionStore  # noqa: E402
from django_otp import DEVICE_ID_SESSION_KEY  # noqa: E402
from django_otp.plugins.otp_totp.models import TOTPDevice  # noqa: E402

if not str(settings.DATABASES["default"]["NAME"]).endswith("_navegador"):
    raise SystemExit("Solo en la base temporal de navegador.")

usuario = User.objects.create_user("admin_navegador", is_staff=True)
app = TOTPDevice.objects.create(user=usuario, name="app", confirmed=True)
sesion = SessionStore()
sesion[SESSION_KEY] = str(usuario.pk)
sesion[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
sesion[HASH_SESSION_KEY] = usuario.get_session_auth_hash()
sesion[DEVICE_ID_SESSION_KEY] = app.persistent_id
sesion.create()
print(sesion.session_key)
