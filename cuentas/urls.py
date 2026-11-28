from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "cuentas"
urlpatterns = [
    path("ingresar/", views.Ingresar.as_view(), name="ingresar"),
    path("salir/", LogoutView.as_view(), name="salir"),
    path("registro/", views.registro, name="registro"),
    path("perfil/", views.perfil, name="perfil"),
    path("cv/", views.cv, name="cv"),
    path("cv/<int:usuario_id>/", views.cv, name="cv_de"),
    path("empresa/", views.datos_empresa, name="empresa"),
]
