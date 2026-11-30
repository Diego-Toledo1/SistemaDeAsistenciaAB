from django.urls import path

from asistencia.celular import views

app_name = "celular"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("activar/", views.activar, name="activar"),
]
