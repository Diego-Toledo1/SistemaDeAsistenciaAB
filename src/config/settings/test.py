"""Pruebas. Usa PostgreSQL de verdad: los triggers de inmutabilidad lo necesitan."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "solo-para-pruebas-no-es-secreto")
# Valores para que las pruebas del dominio corran sin base de datos. Las de
# integración se corren dentro de Docker, donde estas variables ya existen.
for _var, _valor in {
    "DJANGO_ADMIN_RUTA": "administracion/",
    "DB_HOST": "localhost",
    "DB_NAME": "asistencia",
    "DB_USER": "asistencia_owner",
    "DB_PASSWORD": "sin-base-local",
}.items():
    os.environ.setdefault(_var, _valor)

# Las pruebas afirman estos números: no deben depender del .env de cada quien.
os.environ |= {
    "CELULAR_CODIGO_MINUTOS": "15",
    "ADMIN_CONTRASENA_MIN": "10",
    "ADMIN_TEMPORAL_HORAS": "24",
    "CELULAR_FICHA_SEGUNDOS": "120",
    "CELULAR_DUDA_SEGUNDOS": "600",
    # Llave fija de pruebas (no protege nada real): 32 bytes en base64.
    "REPORTES_LLAVE": "cHJ1ZWJhcy1zb2xvLXBydWViYXMtc29sby1wcnVlYmE=",
    "REPORTES_REEMPLAZOS_MES": "2",
    "SEGUNDO_FACTOR_LLAVE": "c2VndW5kby1mYWN0b3ItcHJ1ZWJhcy1zb2xvLXBydWU=",
    "LIMITE_NOMBRE": "20,10,2",
    "LIMITE_ACTIVACION": "10,10,10",
    "LIMITE_ADMIN_PASSWORD": "5,15,15",
    "LIMITE_ADMIN_2FA": "5,15,15",
    "LIMITE_ADMIN_2FA_DIA": "20,1440,1440",
    "LIMITE_ADMIN_2FA_ALTA": "5,15,15",
    "LIMITE_ADMIN_CAMBIO": "5,15,15",
    "LIMITE_ADMIN_RESPALDO": "5,15,15",
    "DJANGO_PROXIES_CONFIABLES": "",
}

from config.settings.base import *  # noqa: E402, F403

DEBUG = False
SECURE_SSL_REDIRECT = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # rapidez en pruebas
