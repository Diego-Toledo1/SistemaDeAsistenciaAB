"""Lógica de negocio de asistencia, en Python puro.

Este paquete no importa Django, no toca la base de datos ni HTTP: recibe datos
y reglas, y devuelve resultados. Así se puede probar en los bordes sin
infraestructura, y las reglas (que todavía no aprueba el jefe) se cambian
desde la configuración, no desde el código.
"""
