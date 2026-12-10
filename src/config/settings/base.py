"""Configuración común. Los secretos y datos del entorno vienen de variables de
entorno; nunca se escriben aquí. Los valores por defecto son los seguros
(producción); ``dev.py`` y ``test.py`` relajan solo lo necesario.
"""

from __future__ import annotations

import base64
import os
from ipaddress import ip_network
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def env(nombre: str, defecto: str | None = None) -> str:
    valor = os.environ.get(nombre, defecto)
    if valor is None or valor == "":
        raise ImproperlyConfigured(f"Falta la variable de entorno {nombre}.")
    return valor


def env_bool(nombre: str, defecto: bool = False) -> bool:
    return os.environ.get(nombre, str(defecto)).strip().lower() in {"1", "true", "si", "sí"}


def env_lista(nombre: str, defecto: str = "") -> list[str]:
    return [v.strip() for v in os.environ.get(nombre, defecto).split(",") if v.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_lista("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    # Antes del admin: sustituye su plantilla base_site.html.
    "asistencia.seguridad.apps.SeguridadConfig",
    # No autodescubre: solo aparece lo que registra config/urls.py.
    "config.admin.AdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "asistencia.catalogos",
    "asistencia.personal",
    "asistencia.dispositivos",
    "asistencia.registros",
    "asistencia.configuracion",
    "asistencia.auditoria",
    "asistencia.reportes",
    "asistencia.celular",
    "asistencia.panel",
    "django_otp",
    "django_otp.plugins.otp_totp",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "asistencia.celular.acceso.CelularMiddleware",
    "asistencia.panel.acceso.PanelMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES: list[dict[str, object]] = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("DB_HOST"),
        "PORT": env("DB_PORT", "5432"),
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}

# Rol con el que corre la aplicación (sin UPDATE/DELETE sobre las tablas de
# solo inserción). Las migraciones corren con el rol dueño.
DB_ROL_APP = os.environ.get("DB_ROL_APP", "")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
# D-041. Menos de 8 no se acepta ni con segundo factor.
ADMIN_CONTRASENA_MIN = int(env("ADMIN_CONTRASENA_MIN", "10"))
if ADMIN_CONTRASENA_MIN < 8:
    raise ImproperlyConfigured("ADMIN_CONTRASENA_MIN debe ser 8 o más.")
ADMIN_TEMPORAL_HORAS = int(env("ADMIN_TEMPORAL_HORAS", "24"))
if ADMIN_TEMPORAL_HORAS < 1:
    raise ImproperlyConfigured("ADMIN_TEMPORAL_HORAS debe ser 1 o más.")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": ADMIN_CONTRASENA_MIN},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-mx"
TIME_ZONE = "America/Mexico_City"  # solo para mostrar; los cálculos usan la zona del puesto
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Redes de los proxies (Coolify) cuyo X-Forwarded-For se cree. Vacío: ninguno.
PROXIES_CONFIABLES = [ip_network(r) for r in env_lista("DJANGO_PROXIES_CONFIABLES")]

OTP_TOTP_ISSUER = "Asistencia A&B"
# La espera propia de django-otp se sustituye por LIMITES_INTENTOS (D-040): no se
# reinicia a los 15 minutos (D-033) y rechaza códigos correctos sin avisar.
OTP_TOTP_THROTTLE_FACTOR = 0
# Cuánto dura una sesión con contraseña pero sin segundo factor.
ADMIN_2FA_PENDIENTE_MINUTOS = 10


def _limite(nombre: str, intentos: int, ventana_min: int, bloqueo_min: int) -> dict[str, int]:
    """Configurable con LIMITE_<NOMBRE>=intentos,ventana_min,bloqueo_min."""
    texto = env(f"LIMITE_{nombre}", f"{intentos},{ventana_min},{bloqueo_min}")
    valores = [int(v) for v in texto.split(",")]
    if len(valores) != 3 or min(valores) < 1:
        raise ImproperlyConfigured(f"LIMITE_{nombre} debe ser tres números mayores que cero.")
    return dict(zip(("intentos", "ventana_min", "bloqueo_min"), valores, strict=True))


LIMITES_INTENTOS = {
    "activacion": _limite("ACTIVACION", 10, 10, 10),  # por IP (D-032)
    "nombre": _limite("NOMBRE", 20, 10, 2),  # nombres no encontrados, por celular (D-043)
    "admin_password": _limite("ADMIN_PASSWORD", 5, 15, 15),  # por cuenta (D-033)
    "admin_2fa": _limite("ADMIN_2FA", 5, 15, 15),  # por cuenta (D-033)
    "admin_2fa_dia": _limite("ADMIN_2FA_DIA", 20, 1440, 1440),  # tope diario (D-040)
    "admin_2fa_alta": _limite("ADMIN_2FA_ALTA", 5, 15, 15),  # al configurar una app
    "admin_cambio": _limite("ADMIN_CAMBIO", 5, 15, 15),  # contraseña actual al cambiarla
    "admin_respaldo": _limite("ADMIN_RESPALDO", 5, 15, 15),  # códigos de respaldo
}

# --- Celulares del puesto ---------------------------------------------------
CELULAR_CODIGO_MINUTOS = int(env("CELULAR_CODIGO_MINUTOS", "15"))
if CELULAR_CODIGO_MINUTOS < 1:
    raise ImproperlyConfigured("CELULAR_CODIGO_MINUTOS debe ser 1 o más.")
# Cuánto vale el paso entre "Continuar" y oprimir el botón.
CELULAR_FICHA_SEGUNDOS = int(env("CELULAR_FICHA_SEGUNDOS", "120"))
if CELULAR_FICHA_SEGUNDOS < 1:
    raise ImproperlyConfigured("CELULAR_FICHA_SEGUNDOS debe ser 1 o más.")
# Para escribir una duda en el celular (D-101): 10 minutos.
CELULAR_DUDA_SEGUNDOS = int(env("CELULAR_DUDA_SEGUNDOS", "600"))
if not 60 <= CELULAR_DUDA_SEGUNDOS <= 3600:
    raise ImproperlyConfigured("CELULAR_DUDA_SEGUNDOS debe estar entre 60 y 3600.")
# 400 días es el máximo que respetan los navegadores; se renueva con el uso.
CELULAR_COOKIE_DIAS = 400

# Ruta del admin de Django. Sin valor por defecto: en producción no debe ser obvia.
ADMIN_RUTA = env("DJANGO_ADMIN_RUTA").strip("/") + "/"
if ADMIN_RUTA == "/":
    raise ImproperlyConfigured("DJANGO_ADMIN_RUTA no puede quedar vacía.")

DEFAULT_EXCEPTION_REPORTER_FILTER = "config.reportes.FiltroReportes"

# --- Seguridad (valores de producción) -------------------------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_AGE = 8 * 60 * 60
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_TRUSTED_ORIGINS = env_lista("DJANGO_CSRF_TRUSTED_ORIGINS")
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 1_048_576

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

# Permite ``sembrar_prueba``. Solo ``dev.py`` lo activa; el comando además exige DEBUG.
DATOS_DE_PRUEBA = False

# Reportes (P-007, especificación 7.1): segundos mínimos con el reporte a la vista
# antes de poder exportarlo. Regla de negocio: se ajusta aquí, no en el código.
REPORTES_SEGUNDOS_VERIFICACION = 60

# Llave (32 bytes en base64) que cifra la contraseña mensual de los reportes
# (D-134). Vive fuera de la base. Vacía: no se exporta (se avisa en Reportes).
REPORTES_LLAVE = os.environ.get("REPORTES_LLAVE", "").strip()
# Reemplazos de la contraseña del mes si se pierde la llave (D-145). Pasado el
# límite se permite otro, marcado en la bitácora como fuera del límite.
REPORTES_REEMPLAZOS_MES = int(os.environ.get("REPORTES_REEMPLAZOS_MES", "2"))
if REPORTES_REEMPLAZOS_MES < 0:
    raise ImproperlyConfigured("REPORTES_REEMPLAZOS_MES debe ser 0 o más.")

# Llave (32 bytes en base64) que cifra en la base la clave de la app del segundo
# factor. Vive fuera de la base. Vacía: se guarda en claro y check --deploy avisa.
SEGUNDO_FACTOR_LLAVE = os.environ.get("SEGUNDO_FACTOR_LLAVE", "").strip()
for _nombre in ("SEGUNDO_FACTOR_LLAVE", "REPORTES_LLAVE"):
    _texto = globals()[_nombre]
    try:
        _ok = not _texto or len(base64.b64decode(_texto, validate=True)) == 32
    except ValueError:
        _ok = False
    if not _ok:
        raise ImproperlyConfigured(f"{_nombre} debe ser de 32 bytes en base64.")
