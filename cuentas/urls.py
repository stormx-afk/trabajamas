from django.contrib.auth import views as auth_views
from django.contrib.auth.views import LogoutView
from django.urls import reverse_lazy
from django.urls import path

from . import views
from .forms import NuevaClaveForm

app_name = "cuentas"
urlpatterns = [
    path("ingresar/", views.Ingresar.as_view(), name="ingresar"),
    path("salir/", LogoutView.as_view(), name="salir"),
    path("registro/", views.registro, name="registro"),
    path("postulante/", views.ingreso_dni, name="ingreso_dni"),
    path("postulante/confirmar/", views.confirmar_dni, name="confirmar_dni"),
    path("empleador/", views.IngresarEmpleador.as_view(), name="ingresar_empleador"),
    path("empleador/registro/", views.registro_empleador, name="registro_empleador"),
    path("empleador/identificar/", views.identificar_empleador, name="identificar_empleador"),
    path("cambiar-clave/", views.CambiarClave.as_view(), name="cambiar_clave"),
    path("clave-cambiada/", auth_views.PasswordChangeDoneView.as_view(
        template_name="cuentas/clave_cambiada.html"), name="clave_cambiada"),
    path("empleador/recuperar/", views.recuperar_contrasena, name="recuperar"),
    path("empleador/restablecer/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        form_class=NuevaClaveForm, template_name="cuentas/restablecer.html", success_url=reverse_lazy("cuentas:restablecida")), name="restablecer"),
    path("empleador/restablecida/", auth_views.PasswordResetCompleteView.as_view(
        template_name="cuentas/restablecida.html"), name="restablecida"),
    path("empleador/registro/cuenta/", views.registro_empleador_cuenta, name="registro_empleador_cuenta"),
    path("perfil/", views.perfil, name="perfil"),
    path("documentos/subir/", views.subir_documento, name="subir_documento"),
    path("documentos/<int:pk>/", views.ver_documento, name="ver_documento"),
    path("documentos/<int:pk>/borrar/", views.borrar_documento, name="borrar_documento"),
    path("cv/", views.cv, name="cv"),
    path("cv/<int:usuario_id>/", views.cv, name="cv_de"),
    path("empresa/", views.datos_empresa, name="empresa"),
]
