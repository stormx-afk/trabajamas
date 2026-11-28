from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def solo(rol):
    """Restringe una vista a 'joven', 'empleador' o 'moderador'."""

    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(request, *args, **kwargs):
            u = request.user
            permitido = {"joven": u.es_joven, "empleador": u.es_empleador, "moderador": u.es_moderador}[rol]
            if not permitido:
                messages.error(request, "No tienes permiso para entrar a esa sección.")
                return redirect("inicio")
            if rol == "empleador" and not hasattr(u, "empresa") and vista.__name__ != "datos_empresa":
                messages.info(request, "Primero completa los datos de tu negocio.")
                return redirect("cuentas:empresa")
            return vista(request, *args, **kwargs)

        return envoltura

    return decorador
