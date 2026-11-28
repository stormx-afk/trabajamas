from django.shortcuts import redirect
from django.urls import reverse

LIBRES = ("/cuentas/cambiar-clave/", "/cuentas/clave-cambiada/", "/cuentas/salir/", "/static/", "/terminos-y-privacidad/")


class CambioDeClaveObligatorio:
    """Si la cuenta tiene una contraseña inicial o temporal, obliga a cambiarla antes de seguir."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated and getattr(u, "debe_cambiar_clave", False) \
                and not request.path.startswith(LIBRES):
            return redirect(reverse("cuentas:cambiar_clave"))
        return self.get_response(request)
