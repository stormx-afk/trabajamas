from django.contrib import admin

from .models import HistorialPostulacion, Oferta, Postulacion, Reporte


@admin.register(Oferta)
class OfertaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "empleador", "rubro", "zona", "estado", "fuente", "fecha_vencimiento", "es_ejemplo")
    list_filter = ("estado", "rubro", "zona", "fuente", "tipo_contrato", "es_ejemplo")
    search_fields = ("titulo", "descripcion", "nombre_empleador", "empresa__nombre")


class HistorialInline(admin.TabularInline):
    model = HistorialPostulacion
    extra = 0
    readonly_fields = ("estado", "cambiado_por", "nota", "fecha")


@admin.register(Postulacion)
class PostulacionAdmin(admin.ModelAdmin):
    list_display = ("joven", "oferta", "estado", "creada")
    list_filter = ("estado",)
    inlines = [HistorialInline]


admin.site.register(Reporte)
