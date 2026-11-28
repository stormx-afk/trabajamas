"""
Deja la base lista para uso real (se ejecuta en cada despliegue, desde build.sh):
  - Borra TODOS los datos de prueba: ofertas simuladas, empresas y postulantes de ejemplo (y sus postulaciones).
  - Se asegura de que exista la cuenta "moderador". Su contraseña sale de la variable de entorno
    CLAVE_MODERADOR (o CLAVE_DEMO, por compatibilidad). Nunca está escrita en el código.
Es seguro ejecutarlo varias veces: no toca cuentas ni ofertas reales.
"""
import os
import secrets

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from cuentas.models import Usuario
from ofertas.models import Oferta

USUARIOS_DE_EJEMPLO = ["luz@ejemplo.pe", "951100202", "andrea@ejemplo.pe", "kevin@ejemplo.pe"]


class Command(BaseCommand):
    help = "Quita los datos de prueba y prepara la cuenta del moderador."

    @transaction.atomic
    def handle(self, *args, **opts):
        n_ofertas, _ = Oferta.objects.filter(es_ejemplo=True).delete()
        demo = Usuario.objects.filter(
            Q(username__endswith="@demo.trabajamas") | Q(username__in=USUARIOS_DE_EJEMPLO)
        ).exclude(username="moderador")
        n_usuarios = demo.count()
        demo.delete()

        clave = os.environ.get("CLAVE_MODERADOR") or os.environ.get("CLAVE_DEMO")
        mod, creado = Usuario.objects.get_or_create(
            username="moderador",
            defaults={"rol": "moderador", "is_staff": True, "is_superuser": True, "first_name": "Moderador",
                      "last_name": "TRABAJA +", "acepto_tratamiento_datos": timezone.now()})
        if mod.email and mod.email.endswith("@demo.trabajamas"):
            mod.email = None
        import hashlib
        import hmac
        from django.conf import settings
        # Huella con la SECRET_KEY: permite saber si la variable cambió sin guardar la contraseña.
        huella = hmac.new(settings.SECRET_KEY.encode(), clave.encode(), hashlib.sha256).hexdigest() if clave else ""
        if clave and (creado or mod.clave_inicial_huella != huella):
            # Se aplica solo cuando el valor de la variable es nuevo: si el moderador ya la cambió, no se pisa.
            mod.set_password(clave)
            mod.clave_inicial_huella = huella
            mod.debe_cambiar_clave = True
        elif not clave and creado:
            clave = "Mod-" + secrets.token_urlsafe(10)
            mod.set_password(clave)
            mod.debe_cambiar_clave = True
            self.stdout.write(self.style.WARNING(f"Contraseña inicial del moderador: {clave} "
                                                 "(defínela en Render con la variable CLAVE_MODERADOR)"))
        mod.save()
        self.stdout.write(self.style.SUCCESS(
            f"Producción lista: {n_ofertas} registros de prueba borrados ({n_usuarios} cuentas de ejemplo). "
            f"Moderador {'creado' if creado else 'actualizado'}."))
