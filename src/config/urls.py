from django.conf import settings
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path

import asistencia.dispositivos.admin  # noqa: F401 (registra celulares y códigos)

urlpatterns: list[URLPattern | URLResolver] = [
    path("celular/", include("asistencia.celular.urls")),
    path("panel/", include("asistencia.panel.urls")),
    path(settings.ADMIN_RUTA, admin.site.urls),
]
