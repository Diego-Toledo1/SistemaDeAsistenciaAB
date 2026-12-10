from django.apps import AppConfig


class SeguridadConfig(AppConfig):
    name = "asistencia.seguridad"
    label = "seguridad"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from asistencia.seguridad import comprobaciones  # noqa: F401 (registra)
