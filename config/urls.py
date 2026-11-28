from django.contrib import admin
from django.urls import include, path

from gestion import views as gestion_views
from ofertas.views import inicio, portada, terminos

admin.site.site_header = "Trabaja+ · Administración"
admin.site.site_title = "Trabaja+"

urlpatterns = [
    path("", portada, name="portada"),
    path("inicio/", inicio, name="inicio"),
    path("terminos-y-privacidad/", terminos, name="terminos"),
    path("avisos/", gestion_views.avisos, name="avisos"),
    path("encuesta/", gestion_views.encuesta, name="encuesta"),
    path("cuentas/", include("cuentas.urls")),
    path("ofertas/", include("ofertas.urls")),
    path("gestion/", include("gestion.urls")),
    path("admin/", admin.site.urls),
]
