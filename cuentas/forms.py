from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from django.utils.safestring import mark_safe

from ofertas.catalogos import RUBROS
from .models import Empresa, PerfilJoven, Usuario, validar_dni, validar_ruc, validar_whatsapp

ACEPTO_LABEL = mark_safe('Acepto los <a href="/terminos-y-privacidad/" target="_blank">términos de uso y la política de privacidad</a> '
                         "y autorizo el tratamiento de mis datos personales según la Ley N.° 29733.")


# ---------- Contraseña del empleador: sencilla, de 4 a 6 letras o números ----------
CLAVE_EMPLEADOR_MIN, CLAVE_EMPLEADOR_MAX = 4, 6
AYUDA_CLAVE_EMPLEADOR = "De 4 a 6 caracteres. Puedes usar letras, números o ambos."


def campo_clave_empleador(label, ayuda=None, autocomplete="new-password"):
    """Campo de contraseña del empleador: sin reglas de complejidad, máximo 6 caracteres."""
    return forms.CharField(
        label=label, help_text=ayuda, strip=False,
        min_length=CLAVE_EMPLEADOR_MIN, max_length=CLAVE_EMPLEADOR_MAX,
        error_messages={
            "required": "Escribe una contraseña.",
            "min_length": f"La contraseña debe tener al menos {CLAVE_EMPLEADOR_MIN} caracteres.",
            "max_length": f"La contraseña puede tener como máximo {CLAVE_EMPLEADOR_MAX} caracteres.",
        },
        widget=forms.PasswordInput(attrs={"maxlength": str(CLAVE_EMPLEADOR_MAX), "autocomplete": autocomplete,
                                          "data-ver-clave": ""}),
    )


class IngresarForm(AuthenticationForm):
    username = forms.CharField(label="Correo o número de WhatsApp", max_length=150)
    error_messages = {
        "invalid_login": "Datos incorrectos. Revisa tu correo/WhatsApp y contraseña.",
        "inactive": "Esta cuenta está bloqueada. Escríbenos si crees que es un error.",
    }


class RegistroForm(forms.Form):
    nombres = forms.CharField(max_length=80)
    apellidos = forms.CharField(max_length=80)
    email = forms.EmailField(label="Correo", required=False)
    whatsapp = forms.CharField(label="WhatsApp", max_length=9, required=False, validators=[validar_whatsapp],
                               widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "9XXXXXXXX"}))
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput, help_text="Mínimo 8 caracteres.")
    password2 = forms.CharField(label="Repite la contraseña", widget=forms.PasswordInput)
    acepto = forms.BooleanField(label=ACEPTO_LABEL)

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email and Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email

    def clean_whatsapp(self):
        numero = (self.cleaned_data.get("whatsapp") or "").strip()
        if numero and Usuario.objects.filter(whatsapp=numero).exists():
            raise forms.ValidationError("Ya existe una cuenta con este número.")
        return numero

    def clean(self):
        datos = super().clean()
        if not datos.get("email") and not datos.get("whatsapp") and not self.errors.get("email") and not self.errors.get("whatsapp"):
            raise forms.ValidationError("Ingresa al menos tu correo o tu número de WhatsApp.")
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Las contraseñas no coinciden.")
        if p1:
            try:
                validate_password(p1)
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return datos

    def save(self):
        d = self.cleaned_data
        usuario = Usuario(
            rol="joven", first_name=d["nombres"], last_name=d["apellidos"],
            email=d["email"] or None, whatsapp=d["whatsapp"] or None,
            acepto_tratamiento_datos=timezone.now(),
        )
        usuario.set_password(d["password1"])
        usuario.save()
        if usuario.es_joven:
            PerfilJoven.objects.create(usuario=usuario, nombres=d["nombres"], apellidos=d["apellidos"])
        return usuario


class PerfilJovenForm(forms.ModelForm):
    correo = forms.EmailField(label="Correo electrónico", required=False,
                              help_text="Aquí te llegará la respuesta de los empleadores.")
    celular = forms.CharField(label="Celular (WhatsApp)", max_length=9, required=False, validators=[validar_whatsapp],
                              widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "9XXXXXXXX"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        u = self.instance.usuario if self.instance.pk else None
        if u is not None:
            self.fields["correo"].initial, self.fields["celular"].initial = u.email, u.whatsapp
        self.order_fields(["nombres", "apellidos", "correo", "celular"] + [c for c in self.fields
                                                                           if c not in ("nombres", "apellidos", "correo", "celular")])
        from ofertas.forms import configurar_ubigeo
        configurar_ubigeo(self, self.instance.distrito if self.instance.distrito_id else None, requerido=False)
        self.fields["distrito"].label = "Distrito donde vives"

    class Meta:
        model = PerfilJoven
        fields = ["nombres", "apellidos", "fecha_nacimiento", "distrito", "disponibilidad", "sobre_mi", "formacion", "experiencia",
                  "habilidades", "mostrar_whatsapp", "mostrar_correo", "mostrar_edad"]
        widgets = {
            "fecha_nacimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "sobre_mi": forms.Textarea(attrs={"rows": 3}),
            "formacion": forms.Textarea(attrs={"rows": 3}),
            "experiencia": forms.Textarea(attrs={"rows": 3}),
            "habilidades": forms.TextInput(),
        }


def _correo_y_celular_libres(form, usuario):
    d = form.cleaned_data
    correo = (d.get("correo") or "").strip().lower()
    celular = (d.get("celular") or "").strip()
    if correo and Usuario.objects.filter(email__iexact=correo).exclude(pk=usuario.pk).exists():
        form.add_error("correo", "Ese correo ya está registrado en otra cuenta.")
    if celular and Usuario.objects.filter(whatsapp=celular).exclude(pk=usuario.pk).exists():
        form.add_error("celular", "Ese número ya está registrado en otra cuenta.")
    return correo, celular


class EmpresaForm(forms.ModelForm):
    email = forms.EmailField(label="Correo de la cuenta", required=False,
                             help_text="Necesario para recuperar tu contraseña y recibir avisos.")

    def __init__(self, *args, usuario=None, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)
        if usuario is not None:
            self.fields["email"].initial = usuario.email
        if self.instance.pk and self.instance.validada_en:
            # Datos oficiales (SUNAT/RENIEC): se muestran, pero no se pueden cambiar a mano.
            self.fields["ruc"].disabled = True
            self.fields["ruc"].help_text = "Validado con SUNAT." if self.instance.ruc else ""
            if self.instance.tipo_persona == "natural":
                self.fields["contacto_nombre"].disabled = True
                self.fields["contacto_nombre"].help_text = "Titular validado con RENIEC."
            if not self.instance.ruc:
                del self.fields["ruc"]
        from ofertas.forms import configurar_ubigeo
        configurar_ubigeo(self, self.instance.distrito if self.instance.pk and self.instance.distrito_id else None,
                          requerido=False)

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email and Usuario.objects.filter(email__iexact=email).exclude(pk=getattr(self.usuario, "pk", None)).exists():
            raise forms.ValidationError("Ese correo ya está registrado en otra cuenta.")
        return email

    class Meta:
        model = Empresa
        fields = ["nombre", "ruc", "rubro", "distrito", "direccion", "contacto_nombre"]



class IngresoDNIForm(forms.Form):
    """Postulante: solo el número de DNI. Los nombres se obtienen de RENIEC."""

    dni = forms.CharField(label="Número de DNI", max_length=8, validators=[validar_dni],
                          widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "8 dígitos",
                                                        "autocomplete": "off", "autofocus": True, "maxlength": 8}))


class ConfirmarDNIForm(forms.Form):
    """Primer ingreso: el postulante confirma los datos de RENIEC. Solo se pide lo indispensable."""

    correo = forms.EmailField(label="Correo electrónico", required=False,
                              help_text="Opcional ahora; aquí te llegarán las respuestas de los empleadores.")

    whatsapp = forms.CharField(label="WhatsApp", max_length=9, required=False, validators=[validar_whatsapp],
                               help_text="Opcional. Para que los empleadores puedan contactarte.",
                               widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "9XXXXXXXX"}))
    acepto = forms.BooleanField(label=ACEPTO_LABEL)

    def clean_whatsapp(self):
        numero = (self.cleaned_data.get("whatsapp") or "").strip()
        if numero and Usuario.objects.filter(whatsapp=numero).exists():
            raise forms.ValidationError("Este número ya está registrado en otra cuenta.")
        return numero

    def clean_correo(self):
        correo = (self.cleaned_data.get("correo") or "").strip().lower()
        if correo and Usuario.objects.filter(email__iexact=correo).exists():
            raise forms.ValidationError("Este correo ya está registrado en otra cuenta.")
        return correo


class IngresarEmpleadorForm(AuthenticationForm):
    username = forms.CharField(label="Usuario, RUC o DNI", max_length=150,
                               widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}))
    error_messages = {
        "invalid_login": "Usuario (o RUC/DNI) o contraseña incorrectos.",
        "inactive": "Esta cuenta está bloqueada. Escríbenos si crees que es un error.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].widget.attrs["data-ver-clave"] = ""

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not (user.es_empleador or user.es_moderador):
            raise forms.ValidationError(
                "Esta entrada es para empleadores. Si buscas trabajo, usa «Ingreso con DNI – Postulante».",
                code="no_empleador")


class EmpleadorDocumentoForm(forms.Form):
    """Paso 1 del registro de empleador: solo el número. Por la cantidad de dígitos se sabe si es RUC o DNI."""

    documento = forms.CharField(label="RUC o DNI", max_length=11,
                                help_text="Empresa o negocio con RUC: 11 dígitos. Persona natural sin RUC: DNI de 8 dígitos.",
                                widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off",
                                                              "autofocus": True, "maxlength": 11,
                                                              "data-identificar": "empleador"}))

    def clean(self):
        d = super().clean()
        doc = (d.get("documento") or "").strip().replace(" ", "")
        if not doc:
            return d
        try:
            if len(doc) == 11:
                validar_ruc(doc)
                d["tipo_persona"] = "empresa"
            elif len(doc) == 8:
                validar_dni(doc)
                d["tipo_persona"] = "natural"
            else:
                raise forms.ValidationError("x")
        except forms.ValidationError:
            self.add_error("documento", "Escribe un RUC de 11 dígitos (empieza con 10 o 20) o un DNI de 8 dígitos.")
            return d
        if Usuario.objects.filter(documento=doc, rol="empleador").exists():
            self.add_error("documento", "Ya existe una cuenta de empleador con este documento. Ingresa con tu contraseña.")
        d["documento"] = doc
        return d


class EmpleadorCuentaForm(forms.Form):
    """Paso 2: datos de contacto y contraseña. La identidad ya viene validada de RENIEC/SUNAT."""

    nombre = forms.CharField(label="Nombre comercial", max_length=120, required=False,
                             help_text="Cómo te verán los postulantes. Si lo dejas vacío se usa el nombre oficial.")
    contacto_nombre = forms.CharField(label="Persona de contacto", max_length=100)
    rubro = forms.ChoiceField(choices=RUBROS)
    usuario = forms.RegexField(
        label="Nombre de usuario", max_length=30, regex=r"^[a-zA-Z][a-zA-Z0-9._-]{3,29}$",
        help_text="Con él ingresarás (también puedes usar tu RUC o DNI). 4 a 30 letras, números, punto o guion. Ej.: polleria.leno",
        error_messages={"invalid": "Usa de 4 a 30 caracteres: empieza con una letra; luego letras, números, punto o guion."},
        widget=forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none"}))
    whatsapp = forms.CharField(label="WhatsApp", max_length=9, validators=[validar_whatsapp],
                               widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "9XXXXXXXX"}))
    email = forms.EmailField(label="Correo", help_text="Lo usamos para avisarte de nuevos postulantes y para recuperar tu contraseña.")
    password1 = campo_clave_empleador("Crea tu contraseña", AYUDA_CLAVE_EMPLEADOR)
    password2 = campo_clave_empleador("Repite la contraseña")
    acepto = forms.BooleanField(label=ACEPTO_LABEL)

    def __init__(self, *args, persona_natural=False, **kwargs):
        super().__init__(*args, **kwargs)
        if persona_natural:  # el contacto es el mismo titular del DNI
            del self.fields["contacto_nombre"]
            self.fields["nombre"].label = "Nombre comercial de tu negocio o emprendimiento"
            self.fields["nombre"].help_text = ("Opcional. Ej.: «Juguería Doña Rosa». Los postulantes verán este nombre "
                                               "junto a tus nombres validados con RENIEC.")
        self.fields["whatsapp"].required = False
        self.fields["whatsapp"].label = "Celular / WhatsApp (opcional)"
        self.order_fields(["nombre", "contacto_nombre", "rubro", "email", "usuario", "password1", "password2", "whatsapp", "acepto"])

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email and Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con este correo.")
        return email

    def clean_usuario(self):
        usuario = self.cleaned_data["usuario"].strip().lower()
        if Usuario.objects.filter(username__iexact=usuario).exists() or usuario in ("moderador", "admin"):
            raise forms.ValidationError("Ese nombre de usuario ya está en uso. Prueba otro.")
        return usuario

    def clean_whatsapp(self):
        numero = self.cleaned_data["whatsapp"].strip()
        if Usuario.objects.filter(whatsapp=numero).exists():
            raise forms.ValidationError("Ya existe una cuenta con este número.")
        return numero

    def clean(self):
        d = super().clean()
        p1, p2 = d.get("password1"), d.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Las contraseñas no coinciden.")
        return d


class RecuperarForm(forms.Form):
    dato = forms.CharField(label="Tu RUC, DNI o correo", max_length=150,
                           widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "off"}))


class ClaveEmpleadorMixin:
    """Al recuperar o cambiar la contraseña, el empleador usa la misma regla sencilla del registro.
    El equipo de staff conserva las reglas normales."""

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        if getattr(user, "es_empleador", False):
            self.fields["new_password1"] = campo_clave_empleador("Nueva contraseña", AYUDA_CLAVE_EMPLEADOR)
            self.fields["new_password2"] = campo_clave_empleador("Repite la nueva contraseña")
            if "old_password" in self.fields:
                self.fields["old_password"].widget.attrs["data-ver-clave"] = ""

    def validate_password_for_user(self, user, password_field_name="password2"):
        if getattr(user, "es_empleador", False):
            return
        super().validate_password_for_user(user, password_field_name)


class NuevaClaveForm(ClaveEmpleadorMixin, SetPasswordForm):
    pass


class CambiarClaveForm(ClaveEmpleadorMixin, PasswordChangeForm):
    pass
