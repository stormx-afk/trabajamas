from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .models import Usuario


class CorreoOWhatsappBackend(ModelBackend):
    """Permite iniciar sesión con correo, número de WhatsApp, o RUC/DNI (empleadores)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        dato = username.strip().lower().replace(" ", "")
        candidatos = Usuario.objects.filter(
            Q(email__iexact=dato) | Q(whatsapp=dato) | Q(username__iexact=dato) | Q(documento=dato)
        )
        for usuario in candidatos:
            if usuario.check_password(password) and self.user_can_authenticate(usuario):
                return usuario
        if not candidatos:
            Usuario().set_password(password)  # mismo tiempo de respuesta, evita adivinar cuentas
        return None
