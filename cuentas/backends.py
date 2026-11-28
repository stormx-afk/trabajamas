from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .models import Usuario


class CorreoOWhatsappBackend(ModelBackend):
    """Permite iniciar sesión con correo o con número de WhatsApp."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        dato = username.strip().lower().replace(" ", "")
        try:
            usuario = Usuario.objects.get(Q(email__iexact=dato) | Q(whatsapp=dato) | Q(username__iexact=dato))
        except (Usuario.DoesNotExist, Usuario.MultipleObjectsReturned):
            Usuario().set_password(password)  # mismo tiempo de respuesta, evita adivinar cuentas
            return None
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
