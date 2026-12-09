"""Las tablas de solo inserción no se pueden modificar ni con Django ni con SQL."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.db import DatabaseError, IntegrityError, connection, transaction

from asistencia.auditoria.models import Bitacora
from asistencia.comun.inmutable import RegistroInmutable
from asistencia.configuracion.models import ConfiguracionReglas
from asistencia.registros.models import Checada, Correccion

pytestmark = [pytest.mark.django_db, pytest.mark.integracion]

TABLAS = [
    "registros_checada",
    "registros_correccion",
    "auditoria_bitacora",
    "configuracion_configuracionreglas",
    "personal_vacaciones",
    "personal_cancelacionvacaciones",
    "registros_revisionincidencia",
    "registros_mensajeduda",
    "registros_atencionmensaje",
    "personal_asignacionpuesto",
    "personal_asignacionhorario",
    "dispositivos_movimientocelular",
    "personal_movimientoempleado",
    "seguridad_movimientoadministrador",
]


def test_django_no_permite_modificar_checada(checada: Checada) -> None:
    checada.tipo = "SALIDA"
    with pytest.raises(RegistroInmutable):
        checada.save()
    with pytest.raises(RegistroInmutable):
        checada.delete()
    with pytest.raises(RegistroInmutable):
        Checada.objects.filter(pk=checada.pk).update(tipo="SALIDA")
    with pytest.raises(RegistroInmutable):
        Checada.objects.all().delete()


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE registros_checada SET tipo = 'SALIDA'",
        "DELETE FROM registros_checada",
        "TRUNCATE registros_checada CASCADE",
    ],
)
def test_trigger_bloquea_sql_directo(checada: Checada, sql: str) -> None:
    # Django crea las FK como DEFERRABLE INITIALLY DEFERRED: el fixture deja
    # revisiones pendientes y PostgreSQL rechazaría el TRUNCATE por eso, antes
    # de llegar a nuestro trigger. Se resuelven primero para probar el trigger.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    with (
        pytest.raises(DatabaseError, match="solo inserción"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute(sql)
    assert Checada.objects.get(pk=checada.pk).tipo == "ENTRADA"


@pytest.mark.parametrize("tabla", TABLAS)
def test_todas_las_tablas_inmutables_tienen_trigger(tabla: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_trigger WHERE tgrelid = %s::regclass AND NOT tgisinternal",
            [tabla],
        )
        (total,) = cursor.fetchone()
    assert total == 2


def test_bitacora_y_correccion_son_inmutables(checada: Checada, admin: User) -> None:
    b = Bitacora.objects.create(actor=admin, accion="PRUEBA")
    c = Correccion.objects.create(
        accion="ANULAR",
        empleado=checada.empleado,
        checada=checada,
        motivo="Prueba de inmutabilidad",
        autor=admin,
    )
    for obj in (b, c):
        with pytest.raises(RegistroInmutable):
            obj.save()
        with pytest.raises(RegistroInmutable):
            obj.delete()


@pytest.mark.parametrize("tabla", TABLAS)
def test_rol_de_la_app_solo_lee_e_inserta(tabla: str) -> None:
    rol = settings.DB_ROL_APP
    if not rol:
        pytest.skip("DB_ROL_APP no está configurado")
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [rol])
        if cursor.fetchone() is None:
            pytest.skip(f"El rol {rol} no existe en esta base")
        privilegios = {}
        for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            cursor.execute("SELECT has_table_privilege(%s, %s, %s)", [rol, tabla, p])
            privilegios[p] = cursor.fetchone()[0]
    assert privilegios == {
        "SELECT": True,
        "INSERT": True,
        "UPDATE": False,
        "DELETE": False,
        "TRUNCATE": False,
    }


# --- Restricciones -----------------------------------------------------------


def test_una_checada_por_tipo_y_dia(checada: Checada) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Checada.objects.create(
            empleado=checada.empleado,
            fuera_de_puesto=False,
            zona_horaria="America/Cancun",
            dispositivo=checada.dispositivo,
            puesto=checada.puesto,
            tipo="ENTRADA",
            fecha_local=checada.fecha_local,
            id_solicitud=uuid.uuid4(),
        )


def test_id_solicitud_repetido_se_rechaza(checada: Checada) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Checada.objects.create(
            empleado=checada.empleado,
            fuera_de_puesto=False,
            zona_horaria="America/Cancun",
            dispositivo=checada.dispositivo,
            puesto=checada.puesto,
            tipo="SALIDA_COMIDA",
            fecha_local=checada.fecha_local,
            id_solicitud=checada.id_solicitud,
        )


def test_tipo_de_checada_invalido(checada: Checada) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Checada.objects.create(
            empleado=checada.empleado,
            fuera_de_puesto=False,
            zona_horaria="America/Cancun",
            dispositivo=checada.dispositivo,
            puesto=checada.puesto,
            tipo="CUALQUIERA",
            fecha_local=date(2026, 11, 24),
            id_solicitud=uuid.uuid4(),
        )


@pytest.mark.parametrize(
    "datos",
    [
        {"accion": "ANULAR", "motivo": ""},  # sin motivo
        {"accion": "ANULAR", "motivo": "   "},
        {"accion": "AJUSTAR_HORA", "motivo": "Ajuste sin hora"},  # falta instante
        {"accion": "AGREGAR", "motivo": "Falta tipo", "sin_checada": True},
    ],
)
def test_correccion_incompleta_se_rechaza(
    checada: Checada, admin: User, datos: dict[str, object]
) -> None:
    sin_checada = datos.pop("sin_checada", False)
    with pytest.raises(IntegrityError), transaction.atomic():
        Correccion.objects.create(
            empleado=checada.empleado,
            checada=None if sin_checada else checada,
            autor=admin,
            **datos,
        )


def _manual_completo(checada: Checada) -> dict[str, object]:
    from datetime import UTC, datetime

    return {
        "accion": "AGREGAR",
        "tipo": "ENTRADA",
        "instante_corregido": datetime(2026, 11, 23, 13, tzinfo=UTC),
        "puesto": checada.puesto,
        "zona_horaria": "America/Mexico_City",
        "fuera_de_puesto": False,
        "ubicacion_texto": "Caseta ficticia",
        "motivo": "Registro manual de prueba",
    }


def test_registro_manual_completo_se_guarda(checada: Checada, admin: User) -> None:
    Correccion.objects.create(empleado=checada.empleado, autor=admin, **_manual_completo(checada))


@pytest.mark.parametrize(
    "cambio",
    [
        {"puesto": None},
        {"zona_horaria": None},
        {"tipo": None},
        {"zona_horaria": "Europe/Madrid"},
        {"fuera_de_puesto": None},
        {"ubicacion_texto": ""},
        {"ubicacion_texto": "a b"},
    ],
)
def test_registro_manual_incompleto_se_rechaza(
    checada: Checada, admin: User, cambio: dict[str, object]
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Correccion.objects.create(
            empleado=checada.empleado, autor=admin, **{**_manual_completo(checada), **cambio}
        )


@pytest.mark.parametrize(
    "datos",
    [
        # Apunta a la checada y al registro manual a la vez.
        {"accion": "ANULAR", "con_checada": True, "con_manual": True},
        # Ni a una ni a otro.
        {"accion": "ANULAR"},
        # Un ajuste no lleva datos de registro manual.
        {"accion": "AJUSTAR_HORA", "con_manual": True, "ubicacion_texto": "Caseta ficticia"},
        {"accion": "ANULAR", "con_manual": True, "fuera_de_puesto": False},
        {"accion": "ANULAR", "con_manual": True, "zona_horaria": "America/Mexico_City"},
    ],
)
def test_correccion_de_registro_manual_mal_formada(
    checada: Checada, admin: User, datos: dict[str, object]
) -> None:
    from datetime import UTC, datetime

    manual = Correccion.objects.create(
        empleado=checada.empleado, autor=admin, **_manual_completo(checada)
    )
    datos = dict(datos)
    extra: dict[str, object] = {"motivo": "Corrección de prueba"}
    if datos.pop("con_checada", False):
        extra["checada"] = checada
    if datos.pop("con_manual", False):
        extra["correccion_corregida"] = manual
    if datos["accion"] == "AJUSTAR_HORA":
        extra["instante_corregido"] = datetime(2026, 11, 23, 13, 5, tzinfo=UTC)
    with pytest.raises(IntegrityError), transaction.atomic():
        Correccion.objects.create(empleado=checada.empleado, autor=admin, **datos, **extra)


def test_configuracion_incoherente_no_se_guarda() -> None:
    from asistencia.dominio.reglas import ReglasInvalidas

    with pytest.raises(ReglasInvalidas):
        ConfiguracionReglas.objects.create(
            vigente_desde=date(2027, 1, 1),
            tolerancia_entrada_min=15,
            dias_laborales=[],
            regla_comida="B",
            duracion_comida_min=60,
            tolerancia_comida_min=0,
            minutos_entre_checadas=5,
            dudas_por_dia=3,
            motivo="x",
        )
