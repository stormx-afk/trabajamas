from django.urls import path

from . import views

app_name = "gestion"
urlpatterns = [
    path("", views.panel, name="panel"),
    path("oferta/<int:pk>/revisar/", views.revisar_oferta, name="revisar_oferta"),
    path("ofertas/aprobar-varias/", views.aprobar_varias, name="aprobar_varias"),
    path("empresa/<int:pk>/verificar/", views.verificar_empresa, name="verificar_empresa"),
    path("usuario/<int:pk>/bloquear/", views.bloquear_usuario, name="bloquear_usuario"),
    path("usuario/<int:pk>/clave-temporal/", views.clave_temporal, name="clave_temporal"),
    path("reporte/<int:pk>/atender/", views.atender_reporte, name="atender_reporte"),
    path("registrar-oferta/", views.registrar_externa, name="registrar_externa"),
    path("ofertas/", views.todas_las_ofertas, name="ofertas"),
    path("oferta/<int:pk>/editar/", views.editar_oferta, name="editar_oferta"),
    path("empleadores/", views.empleadores, name="empleadores"),
    path("reportes/", views.reportes, name="reportes"),
    path("reportes/csv/", views.exportar_csv, name="exportar_csv"),
    path("auditoria/", views.auditoria, name="auditoria"),
]
