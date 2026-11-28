from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render

from gestion.models import registrar
from ofertas.models import Postulacion
from .forms import EmpresaForm, IngresarForm, PerfilJovenForm, RegistroForm
from .models import Empresa, PerfilJoven
from .permisos import solo


class Ingresar(LoginView):
    template_name = "cuentas/ingresar.html"
    authentication_form = IngresarForm
    redirect_authenticated_user = True


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")
    form = RegistroForm(request.POST or None, initial={"rol": request.GET.get("rol", "joven")})
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario, backend="cuentas.backends.CorreoOWhatsappBackend")
        registrar(usuario, "Creó su cuenta", usuario, f"Rol: {usuario.get_rol_display()}")
        if usuario.es_empleador:
            messages.success(request, "¡Cuenta creada! Ahora registra los datos de tu negocio.")
            return redirect("cuentas:empresa")
        messages.success(request, "¡Cuenta creada! Completa tu perfil para postular más rápido.")
        return redirect("cuentas:perfil")
    return render(request, "cuentas/registro.html", {"form": form})


@solo("joven")
def perfil(request):
    perfil, _ = PerfilJoven.objects.get_or_create(
        usuario=request.user, defaults={"nombres": request.user.first_name, "apellidos": request.user.last_name}
    )
    form = PerfilJovenForm(request.POST or None, instance=perfil)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Perfil guardado.")
        return redirect("cuentas:perfil")
    return render(request, "cuentas/perfil.html", {"form": form, "perfil": perfil})


@login_required
def cv(request, usuario_id=None):
    """CV imprimible / descargable como PDF.
    El joven ve el suyo; el empleador solo ve el de quien postuló a sus ofertas; el moderador ve todos."""
    if usuario_id is None:
        perfil = get_object_or_404(PerfilJoven, usuario=request.user)
        es_propio = True
    else:
        perfil = get_object_or_404(PerfilJoven, usuario_id=usuario_id)
        es_propio = perfil.usuario_id == request.user.id
        if not es_propio and not request.user.es_moderador:
            postulo = request.user.es_empleador and hasattr(request.user, "empresa") and Postulacion.objects.filter(
                joven_id=usuario_id, oferta__empresa=request.user.empresa).exists()
            if not postulo:
                messages.error(request, "Solo puedes ver el CV de quienes postularon a tus ofertas.")
                return redirect("inicio")
    return render(request, "cuentas/cv.html", {"perfil": perfil, "u": perfil.usuario, "es_propio": es_propio})


@solo("empleador")
def datos_empresa(request):
    empresa = Empresa.objects.filter(usuario=request.user).first()
    form = EmpresaForm(request.POST or None, instance=empresa)
    if request.method == "POST" and form.is_valid():
        nueva = empresa is None
        empresa = form.save(commit=False)
        empresa.usuario = request.user
        empresa.save()
        registrar(request.user, "Registró su empresa" if nueva else "Editó su empresa", empresa)
        messages.success(request, "Datos guardados. Un moderador verificará tu negocio." if nueva else "Datos actualizados.")
        return redirect("ofertas:panel_empleador")
    return render(request, "cuentas/empresa.html", {"form": form, "empresa": empresa})
