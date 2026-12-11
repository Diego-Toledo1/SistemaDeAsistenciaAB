"""Excel de prueba (datos inventados) para importar en la prueba de navegador.

Uso: excel_importar.py bien|mal. Escribe el archivo en la salida estándar.
"""

import io
import sys

import django

django.setup()

import openpyxl  # noqa: E402

from asistencia.personal import empleados as emp  # noqa: E402
from asistencia.personal.importacion import COLUMNAS  # noqa: E402

hoy = emp.hoy().strftime("%d/%m/%Y")
base = {
    "tipo": "Guardia",
    "empresa": "Empresa ficticia",
    "zona": "Zona de prueba",
    "ciudad": "Ciudad de prueba",
    "servicio": "Vigilancia",
    "puesto": "Caseta Norte",
    "entrada": "07:00",
    "salida": "15:00",
    "fecha_alta": hoy,
    "telefono": "5500000001",
    "nacimiento": "02/04/1960",
    "genero": "Mujer",
}
filas = [
    {**base, "nombre": "Lucía Importada Ficticia"},
    {
        **base,
        "nombre": "Ramón Importado Ficticio",
        "genero": "Hombre",
        "puesto": "Caseta Poniente",
        "zona_horaria": "Centro (Ciudad de México)",
        "entrada": "08:00",
        "salida": "16:00",
    },
]
if sys.argv[1:] == ["mal"]:
    filas[0]["telefono"] = "55-00"
    filas[1]["nombre"] = "Ramón"
libro = openpyxl.Workbook()
hoja = libro.active
hoja.title = "Empleados"
hoja.append([c.titulo for c in COLUMNAS])
for f in filas:
    hoja.append([f.get(c.clave, "") for c in COLUMNAS])
salida = io.BytesIO()
libro.save(salida)
sys.stdout.buffer.write(salida.getvalue())
