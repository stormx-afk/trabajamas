from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone

from gestion.models import registrar
from ofertas.models import Postulacion
from . import identidad
from .forms import RecuperarForm
from .forms import (ConfirmarDNIForm, EmpleadorCuentaForm, EmpleadorDocumentoForm, EmpresaForm, IngresarEmpleadorForm,
                    IngresarForm, IngresoDNIForm, PerfilJovenForm, RegistroForm)
from .models import Empresa, PerfilJoven, Usuario

BACKEND = "cuentas.backends.CorreoOWhatsappBackend"
from .permisos import solo


class Ingresar(LoginView):
    template_name = "cuentas/ingresar.html"
    authentication_form = IngresarForm
    redirect_authenticated_user = True


class IngresarEmpleador(LoginView):
    """Ingreso con cuenta – Empleador: RUC o DNI y contraseña."""
    template_name = "cuentas/ingresar_empleador.html"
    authentication_form = IngresarEmpleadorForm
    redirect_authenticated_user = True

    def get_success_url(self):
        if self.get_redirect_url():
            return self.get_redirect_url()
        return reverse("gestion:panel" if self.request.user.es_moderador else "ofertas:panel_empleador")


def _ubigeo_a_distrito(codigo):
    from ofertas.models import Distrito
    return Distrito.objects.filter(pk=codigo).first() if codigo and len(codigo) == 6 else None


def _es_consulta_js(request):
    return request.headers.get("X-Requested-With") == "fetch"


def _error_de_consulta(e):
    """Mensaje para el usuario y si tiene sentido reintentar. Nunca se inventan datos."""
    if isinstance(e, identidad.NoEncontrado):
        return e.mensaje, False
    if isinstance(e, identidad.ServicioNoConfigurado):
        return e.mensaje, False
    return getattr(e, "mensaje", "") or "No se pudo consultar el documento.", True


def registro_empleador(request):
    """Paso 1: el empleador escribe su RUC (11 dígitos) o DNI (8 dígitos). Se consulta SUNAT o RENIEC
    y se muestra la razón social o los nombres, que no se pueden editar."""
    if request.user.is_authenticated:
        return redirect("portada")
    if request.method == "POST" and request.POST.get("accion") == "otro":
        request.session.pop("empleador_validado", None)
        return redirect("cuentas:registro_empleador")
    datos = request.session.get("empleador_validado") if request.method == "GET" else None
    error, reintentar = None, False
    form = EmpleadorDocumentoForm(request.POST or None)
    if request.method == "POST":
        request.session.pop("empleador_validado", None)
        if form.is_valid():
            tipo, doc = form.cleaned_data["tipo_persona"], form.cleaned_data["documento"]
            if identidad.limite_superado(request):
                error = "Hiciste demasiadas consultas. Espera una hora e inténtalo de nuevo."
            else:
                try:
                    if tipo == "empresa":
                        c = identidad.consultar_ruc(doc)
                        if not c.activo:
                            raise identidad.NoEncontrado()
                        datos = {"tipo": tipo, "documento": doc, "nombre": c.razon_social, "estado": c.estado,
                                 "condicion": c.condicion, "direccion": c.direccion, "ubigeo": c.ubigeo}
                    else:
                        p = identidad.consultar_dni(doc)
                        datos = {"tipo": tipo, "documento": doc, "nombre": p.nombre_completo,
                                 "nombres": p.nombres, "apellidos": p.apellidos}
                    request.session["empleador_validado"] = datos
                    registrar(None, "Consultó documento de empleador", f"{'RUC' if tipo == 'empresa' else 'DNI'} {doc}")
                except identidad.ErrorConsulta as e:
                    if isinstance(e, identidad.NoEncontrado):
                        error = ("No encontramos ese RUC activo en SUNAT. Revisa el número." if tipo == "empresa"
                                 else "Ese DNI no figura en RENIEC. Revisa el número.")
                    else:
                        error, reintentar = _error_de_consulta(e)
    contexto = {"form": form, "datos": datos, "error": error, "reintentar": reintentar}
    if _es_consulta_js(request):
        return render(request, "cuentas/_empleador_identificado.html", contexto)
    return render(request, "cuentas/registro_empleador.html", contexto)


def identificar_empleador(request):
    """Ingreso del empleador: al escribir el RUC o DNI se muestra a qué cuenta corresponde (solo el nombre
    comercial, que ya es público en sus ofertas). La contraseña se sigue pidiendo igual."""
    from django.http import JsonResponse
    numero = (request.GET.get("numero") or "").strip()
    if not numero.isdigit() or len(numero) not in (8, 11):
        return JsonResponse({"estado": "incompleto"})
    if identidad.limite_superado(request):
        return JsonResponse({"estado": "limite", "mensaje": "Demasiadas consultas. Espera una hora."})
    u = Usuario.objects.filter(documento=numero, rol="empleador").select_related("empresa").first()
    if not u:
        return JsonResponse({"estado": "sin_cuenta", "registro": reverse("cuentas:registro_empleador")})
    empresa = getattr(u, "empresa", None)
    nombre = (empresa.nombre if empresa else "") or u.get_full_name()
    validada = bool(empresa and empresa.validada_en) or bool(u.identidad_verificada)
    return JsonResponse({"estado": "ok", "nombre": nombre,
                         "fuente": ("SUNAT" if len(numero) == 11 else "RENIEC") if validada else ""})


def registro_empleador_cuenta(request):
    """Paso 2: contacto y contraseña. Los datos oficiales salen de la sesión, no del formulario."""
    datos = request.session.get("empleador_validado")
    if not datos:
        return redirect("cuentas:registro_empleador")
    natural = datos["tipo"] == "natural"
    form = EmpleadorCuentaForm(request.POST or None, persona_natural=natural,
                               initial={} if natural else {"nombre": datos["nombre"]})
    if request.method == "POST" and form.is_valid():
        if Usuario.objects.filter(documento=datos["documento"], rol="empleador").exists():
            request.session.pop("empleador_validado", None)
            messages.info(request, "Ese documento ya tiene cuenta. Ingresa con tu contraseña.")
            return redirect("cuentas:ingresar_empleador")
        d = form.cleaned_data
        contacto = datos["nombre"] if natural else d["contacto_nombre"]
        partes = contacto.split(" ", 1)
        ahora = timezone.now()
        usuario = Usuario(rol="empleador", documento=datos["documento"], username=d["usuario"], first_name=partes[0][:150],
                          last_name=(partes[1] if len(partes) > 1 else "")[:150], email=d["email"] or None,
                          whatsapp=d["whatsapp"], acepto_tratamiento_datos=ahora, identidad_verificada=ahora)
        usuario.set_password(d["password1"])
        usuario.save()
        estado = f"{datos.get('estado', '')} / {datos.get('condicion', '')}".strip(" /")
        empresa = Empresa.objects.create(
            usuario=usuario, tipo_persona=datos["tipo"], nombre=d["nombre"] or datos["nombre"][:120],
            razon_social=datos["nombre"][:200], ruc=datos["documento"] if not natural else "", rubro=d["rubro"],
            contacto_nombre=contacto[:100], direccion=datos.get("direccion", "")[:160],
            distrito=_ubigeo_a_distrito(datos.get("ubigeo")), estado_sunat=estado[:60], validada_en=ahora)
        request.session.pop("empleador_validado", None)
        login(request, usuario, backend=BACKEND)
        registrar(usuario, "Creó cuenta de empleador", empresa,
                  f"{empresa.get_tipo_persona_display()} validada con {'RENIEC' if natural else 'SUNAT'}")
        messages.success(request, "¡Cuenta creada! Ya puedes publicar ofertas.")
        return redirect("ofertas:panel_empleador")
    return render(request, "cuentas/registro_empleador_cuenta.html", {"form": form, "datos": datos})


def _identificar_postulante(request, dni):
    """Busca los nombres del DNI: primero en las cuentas existentes (sin gastar consultas) y, si es nuevo, en RENIEC.
    Devuelve (datos, error, reintentar)."""
    if identidad.limite_superado(request):
        return None, "Hiciste demasiadas consultas. Espera una hora e inténtalo de nuevo.", False
    usuario = Usuario.objects.filter(documento=dni, rol="joven").first()
    if usuario:  # ya tiene cuenta: no se duplica, solo se identifica
        if not usuario.is_active:
            return None, "Esta cuenta está bloqueada. Escríbenos si crees que es un error.", False
        demo = bool(usuario.email and usuario.email.endswith("@demo.trabajamas"))
        return {"dni": dni, "nombres": usuario.first_name, "apellidos": usuario.last_name, "nuevo": False,
                "demo": demo}, None, False
    try:
        p = identidad.consultar_dni(dni)
    except identidad.NoEncontrado:
        return None, "Ese DNI no figura en RENIEC. Revisa el número.", False
    except identidad.ErrorConsulta as e:
        return (None, *_error_de_consulta(e))
    registrar(None, "Consultó DNI de postulante", f"DNI {dni}")
    return {"dni": dni, "nombres": p.nombres, "apellidos": p.apellidos, "nuevo": True}, None, False


def _destino_seguro(request, siguiente):
    if siguiente and url_has_allowed_host_and_scheme(siguiente, {request.get_host()}, request.is_secure()):
        return siguiente
    return reverse("inicio")


def ingreso_dni(request):
    """Ingreso con DNI – Postulante. Sin usuario, contraseña ni registro.
    1) Escribe su DNI  2) se muestran sus nombres y apellidos (RENIEC)  3) pulsa «Ingresar»."""
    if request.user.is_authenticated and request.user.es_joven:
        return redirect("inicio")
    siguiente = request.POST.get("next") or request.GET.get("next", "")
    accion = request.POST.get("accion", "consultar")
    datos, error, reintentar = None, None, False
    form = IngresoDNIForm(request.POST if request.method == "POST" and accion == "consultar" else None,
                          initial={"dni": request.GET.get("dni", "")})

    if request.method == "POST" and accion == "ingresar":
        datos = request.session.get("dni_validado")
        # El DNI sale de la sesión (lo que se consultó), no del formulario: no se puede cambiar a mano.
        if not datos or datos["dni"] != request.POST.get("dni"):
            messages.info(request, "Vuelve a escribir tu DNI.")
            return redirect("cuentas:ingreso_dni")
        if datos["nuevo"] and not request.POST.get("acepto"):
            error = "Para ingresar acepta los Términos y la Política de privacidad."
        else:
            usuario = Usuario.objects.filter(documento=datos["dni"], rol="joven").first()
            if usuario is None:
                ahora = timezone.now()
                usuario = Usuario(rol="joven", documento=datos["dni"], first_name=datos["nombres"][:150],
                                  last_name=datos["apellidos"][:150], acepto_tratamiento_datos=ahora,
                                  identidad_verificada=ahora)
                usuario.set_unusable_password()  # el postulante no usa contraseña
                usuario.save()
                PerfilJoven.objects.create(usuario=usuario, nombres=datos["nombres"][:80],
                                           apellidos=datos["apellidos"][:80])
                registrar(usuario, "Ingresó por primera vez con DNI", usuario, "Identidad validada con RENIEC")
            elif not usuario.is_active:
                request.session.pop("dni_validado", None)
                messages.error(request, "Esta cuenta está bloqueada. Escríbenos si crees que es un error.")
                return redirect("cuentas:ingreso_dni")
            else:
                registrar(usuario, "Ingresó con DNI", usuario)
            request.session.pop("dni_validado", None)
            login(request, usuario, backend=BACKEND)
            messages.success(request, f"¡Hola, {usuario.first_name.title()}!")
            return redirect(_destino_seguro(request, siguiente))
    elif request.method == "POST":
        request.session.pop("dni_validado", None)
        if form.is_valid():
            datos, error, reintentar = _identificar_postulante(request, form.cleaned_data["dni"])
            if datos:
                request.session["dni_validado"] = datos
    contexto = {"form": form, "datos": datos, "error": error, "reintentar": reintentar, "siguiente": siguiente}
    if _es_consulta_js(request):
        return render(request, "cuentas/_dni_identificado.html", contexto)
    return render(request, "cuentas/ingreso_dni.html", contexto)


def confirmar_dni(request):
    """Dirección antigua: ahora todo ocurre en la misma página del ingreso con DNI."""
    return redirect("cuentas:ingreso_dni")


def registro(request):
    """Registro alternativo de postulantes con correo o WhatsApp y contraseña."""
    if request.user.is_authenticated:
        return redirect("portada")
    if request.GET.get("rol") == "empleador":
        return redirect("cuentas:registro_empleador")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario, backend=BACKEND)
        registrar(usuario, "Creó su cuenta", usuario, f"Rol: {usuario.get_rol_display()}")
        messages.success(request, "¡Cuenta creada! Completa tu perfil para postular más rápido.")
        return redirect("cuentas:perfil")
    return render(request, "cuentas/registro.html", {"form": form})


@solo("joven")
def perfil(request):
    perfil, _ = PerfilJoven.objects.get_or_create(
        usuario=request.user, defaults={"nombres": request.user.first_name, "apellidos": request.user.last_name}
    )
    form = PerfilJovenForm(request.POST or None, instance=perfil)
    if request.user.identidad_verificada:  # nombres validados con RENIEC: no se editan
        for campo in ("nombres", "apellidos"):
            form.fields[campo].disabled = True
            form.fields[campo].help_text = "Dato validado con RENIEC."
    if request.method == "POST" and form.is_valid():
        from .forms import _correo_y_celular_libres
        correo, celular = _correo_y_celular_libres(form, request.user)
        if not form.errors:
            form.save()
            request.user.email, request.user.whatsapp = correo or None, celular or None
            request.user.save(update_fields=["email", "whatsapp"])
            messages.success(request, "Perfil guardado.")
            return redirect("cuentas:perfil")
    from .models import Documento
    documentos = {t: perfil.documento_actual(t) for t, _ in Documento.Tipo.choices}
    return render(request, "cuentas/perfil.html", {
        "form": form, "perfil": perfil, "tipos_documento": Documento.Tipo.choices,
        "documentos": [(t, n, documentos[t]) for t, n in Documento.Tipo.choices]})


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
                return redirect("portada")
    return render(request, "cuentas/cv.html", {"perfil": perfil, "u": perfil.usuario, "es_propio": es_propio})


@solo("empleador")
def datos_empresa(request):
    empresa = Empresa.objects.filter(usuario=request.user).first()
    form = EmpresaForm(request.POST or None, instance=empresa, usuario=request.user)
    if request.method == "POST" and form.is_valid():
        nueva = empresa is None
        empresa = form.save(commit=False)
        empresa.usuario = request.user
        empresa.save()
        nuevo_correo = form.cleaned_data.get("email") or None
        if nuevo_correo != request.user.email:
            request.user.email = nuevo_correo
            request.user.save(update_fields=["email"])
        registrar(request.user, "Registró su empresa" if nueva else "Editó su empresa", empresa)
        messages.success(request, "Datos guardados. Un moderador verificará tu negocio." if nueva else "Datos actualizados.")
        return redirect("ofertas:panel_empleador")
    return render(request, "cuentas/empresa.html", {"form": form, "empresa": empresa})


def _ocultar_correo(correo):
    nombre, _, dominio = correo.partition("@")
    return f"{nombre[:1]}{'*' * max(len(nombre) - 1, 3)}@{dominio}"


def recuperar_contrasena(request):
    """El empleador escribe su RUC, DNI o correo y recibe un enlace para crear una nueva contraseña."""
    from django.contrib.auth.tokens import default_token_generator
    from django.core.mail import send_mail
    from django.db.models import Q
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode
    from gestion.correo import correo_activo

    form = RecuperarForm(request.POST or None)
    resultado = None
    if request.method == "POST" and form.is_valid():
        dato = form.cleaned_data["dato"].strip().lower()
        usuario = Usuario.objects.filter(Q(documento=dato) | Q(email__iexact=dato),
                                         rol__in=["empleador", "moderador"], is_active=True).first()
        if identidad.limite_superado(request):
            resultado = "limite"
        elif not usuario:
            resultado = "no_existe"
        elif not usuario.email:
            resultado = "sin_correo"
        elif not correo_activo():
            resultado = "correo_inactivo"
        else:
            uid = urlsafe_base64_encode(force_bytes(usuario.pk))
            token = default_token_generator.make_token(usuario)
            enlace = request.build_absolute_uri(reverse("cuentas:restablecer", args=[uid, token]))
            send_mail("Recupera tu contraseña de TRABAJA +",
                      f"Hola {usuario.first_name}:\n\nPara crear una nueva contraseña entra a este enlace "
                      f"(vale 2 horas y se usa una sola vez):\n{enlace}\n\n"
                      "Si no lo pediste, ignora este correo; tu contraseña no cambia.\n\n— TRABAJA +",
                      None, [usuario.email], fail_silently=True)
            registrar(usuario, "Pidió recuperar contraseña", usuario)
            resultado = "enviado"
            request.session["correo_oculto"] = _ocultar_correo(usuario.email)
    return render(request, "cuentas/recuperar.html", {
        "form": form, "resultado": resultado, "correo_oculto": request.session.get("correo_oculto", "")})


class CambiarClave(__import__("django.contrib.auth.views", fromlist=["PasswordChangeView"]).PasswordChangeView):
    template_name = "cuentas/cambiar_clave.html"

    def get_success_url(self):
        return reverse("cuentas:clave_cambiada")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        if self.request.user.debe_cambiar_clave:
            self.request.user.debe_cambiar_clave = False
            self.request.user.save(update_fields=["debe_cambiar_clave"])
        registrar(self.request.user, "Cambió su contraseña", self.request.user)
        return respuesta


@login_required
def ver_documento(request, pk):
    """Muestra el PDF solo a quien tiene permiso. Nunca hay un enlace público al archivo."""
    from django.http import Http404
    from .documentos import puede_ver, respuesta_pdf
    from .models import Documento
    doc = Documento.objects.filter(pk=pk).first()
    if not doc or not puede_ver(request.user, doc):
        raise Http404
    if doc.propietario_id != request.user.id:
        registrar(request.user, "Vio un documento", doc, doc.get_tipo_display())
    return respuesta_pdf(doc, descargar=request.GET.get("descargar") == "1")


@solo("joven")
def subir_documento(request):
    from django import forms as f
    from .documentos import CampoPDF, guardar_documento
    from .models import Documento

    class SubirForm(f.Form):
        tipo = f.ChoiceField(choices=Documento.Tipo.choices)
        archivo = CampoPDF(label="Archivo PDF")

    form = SubirForm(request.POST, request.FILES) if request.method == "POST" else None
    if form is not None and form.is_valid():
        doc = guardar_documento(request.user, form.cleaned_data["tipo"], form.cleaned_data["archivo"])
        registrar(request.user, "Subió documento", doc, f"{doc.paginas} página(s)")
        messages.success(request, f"{doc.get_tipo_display()} guardado ({doc.paginas} página(s)).")
    elif form is not None:
        for errores in form.errors.values():
            for e in errores:
                messages.error(request, e)
    return redirect(f"{reverse('cuentas:perfil')}#documentos")


@require_POST
@solo("joven")
def borrar_documento(request, pk):
    from .models import Documento
    from ofertas.models import Postulacion
    from django.db.models import Q
    doc = get_object_or_404(Documento, pk=pk, propietario=request.user)
    usado = Postulacion.objects.filter(Q(cv=doc) | Q(titulo=doc) | Q(certificados=doc)).exclude(
        estado__in=["retirada", "no_seleccionada"]).exists()
    if usado:
        messages.warning(request, "Este documento está en una postulación en curso; sube uno nuevo en su lugar.")
    else:
        doc.delete()
        messages.success(request, "Documento eliminado.")
    return redirect(f"{reverse('cuentas:perfil')}#documentos")
