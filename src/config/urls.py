from django.conf import settings
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path

# El admin de Django solo se usa para entrar (contraseña y segundo factor): no
# registra modelos; todo se hace desde el panel (D-127).

urlpatterns: list[URLPattern | URLResolver] = [
    path("celular/", include("asistencia.celular.urls")),
    path("panel/", include("asistencia.panel.urls")),
    path(settings.ADMIN_RUTA, admin.site.urls),
]
