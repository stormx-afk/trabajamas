from django.contrib import admin
from django.urls import include, path

from ofertas.views import inicio, portada

admin.site.site_header = "Trabaja+ · Administración"
admin.site.site_title = "Trabaja+"

urlpatterns = [
    path("", portada, name="portada"),
    path("inicio/", inicio, name="inicio"),
    path("cuentas/", include("cuentas.urls")),
    path("ofertas/", include("ofertas.urls")),
    path("gestion/", include("gestion.urls")),
    path("admin/", admin.site.urls),
]
