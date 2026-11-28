"""Fotos opcionales: si el archivo existe en static/img/ se muestra; si no, se usa la ilustración."""
from django import template
from django.contrib.staticfiles import finders

register = template.Library()


@register.simple_tag
def foto(nombre):
    """Devuelve la ruta 'img/<nombre>.jpg' (o .jpeg/.png/.webp) si existe, o '' si no."""
    for ext in ("jpg", "jpeg", "png", "webp"):
        ruta = f"img/{nombre}.{ext}"
        if finders.find(ruta):
            return ruta
    return ""
