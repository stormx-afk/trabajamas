from django.urls import path

from . import views

app_name = "ofertas"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("ubigeo/<str:nivel>/", views.ubigeo, name="ubigeo"),
    path("<int:pk>/postular/", views.postular, name="postular"),
    path("<int:pk>/reportar/", views.reportar, name="reportar"),
    path("mis-postulaciones/", views.mis_postulaciones, name="mis_postulaciones"),
    path("postulacion/<int:pk>/retirar/", views.retirar, name="retirar"),
    path("empleador/", views.panel_empleador, name="panel_empleador"),
    path("empleador/publicar/", views.publicar, name="publicar"),
    path("empleador/<int:pk>/editar/", views.publicar, name="editar"),
    path("empleador/<int:pk>/cerrar/", views.cerrar, name="cerrar"),
    path("empleador/<int:pk>/postulantes/", views.postulantes, name="postulantes"),
    path("empleador/postulacion/<int:pk>/estado/", views.cambiar_estado, name="cambiar_estado"),
]
