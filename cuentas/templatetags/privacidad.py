"""Filtros para mostrar datos personales protegidos en las plantillas: {% load privacidad %}."""
from django import template

from cuentas import privacidad

register = template.Library()


@register.filter
def nombre_protegido(usuario_o_texto, apellidos=None):
    """{{ usuario|nombre_protegido }}, {{ perfil|nombre_protegido }} o {{ "Nombre Completo"|nombre_protegido }}."""
    obj = usuario_o_texto
    if hasattr(obj, "nombres") and hasattr(obj, "apellidos"):  # PerfilJoven
        return privacidad.nombre_protegido(obj.nombres, obj.apellidos)
    if hasattr(obj, "first_name"):  # Usuario
        perfil = getattr(obj, "perfil", None) if getattr(obj, "es_joven", False) else None
        if perfil is not None and perfil.nombres:
            return privacidad.nombre_protegido(perfil.nombres, perfil.apellidos)
        return privacidad.nombre_protegido(obj.first_name, obj.last_name)
    return privacidad.nombre_protegido(str(obj or ""), apellidos)


@register.filter
def dni_protegido(valor):
    return privacidad.dni_protegido(valor)


@register.filter
def ruc_protegido(valor):
    return privacidad.ruc_protegido(valor)


@register.filter
def correo_protegido(valor):
    return privacidad.correo_protegido(valor)


@register.filter
def celular_protegido(valor):
    return privacidad.celular_protegido(valor)


@register.filter
def primer_nombre(valor):
    return (str(valor or "").split() or [""])[0].title()
