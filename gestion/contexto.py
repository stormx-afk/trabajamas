from .models import Notificacion


def avisos(request):
    """Cantidad de avisos sin leer (menú) y número de WhatsApp de demostración."""
    from django.conf import settings
    datos = {"avisos_sin_leer": 0, "WHATSAPP_DEMO": settings.WHATSAPP_DEMO}
    u = getattr(request, "user", None)
    if u is not None and u.is_authenticated:
        datos["avisos_sin_leer"] = Notificacion.objects.filter(usuario=u, leida=False).count()
    return datos
