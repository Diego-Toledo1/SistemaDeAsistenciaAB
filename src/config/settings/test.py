"""Pruebas. Usa PostgreSQL de verdad: los triggers de inmutabilidad lo necesitan."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "solo-para-pruebas-no-es-secreto")
# Valores para que las pruebas del dominio corran sin base de datos. Las de
# integración se corren dentro de Docker, donde estas variables ya existen.
for _var, _valor in {
    "DB_HOST": "localhost",
    "DB_NAME": "asistencia",
    "DB_USER": "asistencia_owner",
    "DB_PASSWORD": "sin-base-local",
}.items():
    os.environ.setdefault(_var, _valor)

from config.settings.base import *  # noqa: E402, F403

DEBUG = False
SECURE_SSL_REDIRECT = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # rapidez en pruebas
