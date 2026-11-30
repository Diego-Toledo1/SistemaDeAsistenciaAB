from django.contrib.admin.apps import SimpleAdminConfig


class AdminConfig(SimpleAdminConfig):
    """El admin de Django con segundo factor obligatorio (D-034)."""

    default_site = "asistencia.seguridad.sitio.SitioAdmin"
