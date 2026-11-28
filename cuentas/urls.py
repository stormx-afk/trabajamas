from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "cuentas"
urlpatterns = [
    path("ingresar/", views.Ingresar.as_view(), name="ingresar"),
    path("salir/", LogoutView.as_view(), name="salir"),
    path("registro/", views.registro, name="registro"),
    path("postulante/", views.ingreso_dni, name="ingreso_dni"),
    path("postulante/confirmar/", views.confirmar_dni, name="confirmar_dni"),
    path("empleador/", views.IngresarEmpleador.as_view(), name="ingresar_empleador"),
    path("empleador/registro/", views.registro_empleador, name="registro_empleador"),
    path("empleador/registro/cuenta/", views.registro_empleador_cuenta, name="registro_empleador_cuenta"),
    path("perfil/", views.perfil, name="perfil"),
    path("cv/", views.cv, name="cv"),
    path("cv/<int:usuario_id>/", views.cv, name="cv_de"),
    path("empresa/", views.datos_empresa, name="empresa"),
]
