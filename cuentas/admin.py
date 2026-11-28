from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Empresa, PerfilJoven, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "rol", "email", "whatsapp", "is_active")
    list_filter = ("rol", "is_active", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Trabaja+", {"fields": ("rol", "whatsapp", "acepto_tratamiento_datos")}),)


@admin.register(PerfilJoven)
class PerfilJovenAdmin(admin.ModelAdmin):
    list_display = ("nombres", "apellidos", "zona", "actualizado")
    search_fields = ("nombres", "apellidos", "habilidades")


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ruc", "rubro", "zona", "verificada")
    list_filter = ("verificada", "rubro")
