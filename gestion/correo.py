"""
Envío de correos por la API HTTP de Brevo (https://api.brevo.com/v3/smtp/email).

Render (plan gratis) bloquea los puertos de correo SMTP, por eso se usa HTTPS.
Configuración (solo en el servidor, variables de entorno):
  BREVO_API_KEY     clave de la API de Brevo
  CORREO_REMITENTE  correo verificado en Brevo, que aparece como remitente
Sin esas variables, los correos se escriben en el registro del servidor y no se envían.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

log = logging.getLogger(__name__)


def correo_activo():
    return bool(settings.BREVO_API_KEY and settings.CORREO_REMITENTE)


class BrevoBackend(BaseEmailBackend):
    URL = "https://api.brevo.com/v3/smtp/email"

    def send_messages(self, mensajes):
        enviados = 0
        for m in mensajes:
            if not correo_activo():
                log.info("Correo no enviado (Brevo no configurado): %s -> %s", m.subject, m.to)
                continue
            cuerpo = {
                "sender": {"name": "TRABAJA +", "email": settings.CORREO_REMITENTE},
                "to": [{"email": d} for d in m.to],
                "subject": m.subject,
                "textContent": m.body,
            }
            req = urllib.request.Request(
                self.URL, data=json.dumps(cuerpo).encode("utf-8"), method="POST",
                headers={"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json",
                         "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10):
                    enviados += 1
            except (urllib.error.URLError, TimeoutError) as e:
                log.warning("Brevo no pudo enviar el correo: %s", e)
                if not self.fail_silently:
                    raise
        return enviados
