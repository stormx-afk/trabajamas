from datetime import timedelta

from django import forms
from django.utils import timezone

from .catalogos import FUENTES, JORNADAS, RUBROS, TIPOS_CONTRATO, TIPOS_EMPLEO
from .models import Departamento, Distrito, Oferta, Postulacion, Provincia, Reporte, TipoEmpleo


def opciones(qs, vacio):
    return [("", vacio)] + [(x.pk, str(x)) for x in qs]


class UbigeoMixin:
    """Tres listas encadenadas: departamento -> provincia -> distrito.
    Las opciones de provincia y distrito dependen de lo elegido (también sin JavaScript)."""

    def preparar_ubigeo(self, dep, prov, requerido=False, vacios=("Todas", "Todas", "Todos")):
        self.fields["departamento"].choices = opciones(Departamento.objects.all(), f"{vacios[0]} las regiones" if not requerido else "Elige la región")
        self.fields["provincia"].choices = opciones(Provincia.objects.filter(departamento_id=dep) if dep else [],
                                                    f"{vacios[1]} las provincias" if not requerido else "Elige la provincia")
        self.fields["distrito"].choices = opciones(Distrito.objects.filter(provincia_id=prov) if prov else [],
                                                   f"{vacios[2]} los distritos" if not requerido else "Elige el distrito")
        for nivel in ("departamento", "provincia", "distrito"):
            self.fields[nivel].widget.attrs["data-ubigeo"] = nivel

MAX_DIAS_VIGENCIA = 60


def configurar_ubigeo(form, distrito_inicial=None, requerido=True):
    """Agrega a un ModelForm con campo 'distrito' las listas encadenadas de todo el Perú.
    Sin valor previo, empieza vacío (no se asume ninguna región)."""
    datos = form.data if form.is_bound else None
    if datos is not None:
        dep, prov = datos.get("departamento", ""), datos.get("provincia", "")
    elif distrito_inicial is not None:
        dep, prov = distrito_inicial.provincia.departamento_id, distrito_inicial.provincia_id
    else:
        dep, prov = "", ""
    form.fields["departamento"] = forms.ChoiceField(label="Departamento o región", required=requerido)
    form.fields["provincia"] = forms.ChoiceField(required=requerido)
    form.initial["departamento"], form.initial["provincia"] = dep, prov
    UbigeoMixin.preparar_ubigeo(form, dep, prov, requerido=True)
    form.fields["distrito"] = forms.ModelChoiceField(
        queryset=Distrito.objects.filter(provincia_id=prov) if prov else Distrito.objects.none(),
        required=requerido, empty_label="Elige el distrito", label="Distrito",
        widget=forms.Select(attrs={"data-ubigeo": "distrito"}))
    if distrito_inicial is not None and datos is None:
        form.initial["distrito"] = distrito_inicial.pk
    orden = list(form.fields)
    for campo in ("departamento", "provincia"):
        orden.remove(campo)
    i = orden.index("distrito")
    form.order_fields(orden[:i] + ["departamento", "provincia"] + orden[i:])


from .catalogos import CIUDADES, NIVELES_ESTUDIO, RANGOS_SALARIO


class FiltroForm(UbigeoMixin, forms.Form):
    q = forms.CharField(label="Puesto o palabra clave", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "Ej.: mesero, contador, ventas", "type": "search"}))
    ciudad = forms.ChoiceField(label="Ciudad", required=False, choices=[("", "Todas las ciudades")] + CIUDADES)
    salario = forms.ChoiceField(label="Salario mensual", required=False, choices=[("", "Cualquier salario")] + RANGOS_SALARIO)
    nivel_estudios = forms.ChoiceField(label="Nivel de estudios", required=False,
                                       choices=[("", "Cualquier nivel")] + NIVELES_ESTUDIO)
    confirmacion = forms.ChoiceField(label="Estado de la oferta", required=False, choices=[
        ("", "Confirmadas y por confirmar"), ("confirmado", "Solo CONFIRMADO"), ("por_confirmar", "Solo POR CONFIRMAR")])
    departamento = forms.ChoiceField(label="Región o departamento", required=False)
    provincia = forms.ChoiceField(required=False)
    distrito = forms.ChoiceField(required=False)
    rubro = forms.ChoiceField(label="Categoría laboral", choices=[("", "Todas las categorías")] + RUBROS, required=False)
    tipo_empleo = forms.ChoiceField(label="Tipo de empleo", choices=[("", "Todos los tipos")] + TIPOS_EMPLEO, required=False)
    jornada = forms.ChoiceField(label="Jornada laboral", choices=[("", "Cualquier jornada")] + JORNADAS, required=False)
    tipo = forms.ChoiceField(label="Modalidad", choices=[("", "Empleo y prácticas")] + TIPOS_CONTRATO, required=False)
    orden = forms.ChoiceField(label="Ordenar", required=False, choices=[
        ("", "Recomendadas"), ("recientes", "Más recientes"), ("vence", "Vencen pronto"), ("vacantes", "Más vacantes")])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        datos = self.data or {}
        dep = datos.get("departamento") or ""
        prov = datos.get("provincia") or ""
        if prov and not prov.startswith(dep):  # provincia de otra región: se descarta
            prov = ""
        self.preparar_ubigeo(dep, prov)

    def clean(self):
        d = super().clean()
        if d.get("provincia") and not d["provincia"].startswith(d.get("departamento") or "-"):
            d["provincia"] = ""
        if d.get("distrito") and not d["distrito"].startswith(d.get("provincia") or "-"):
            d["distrito"] = ""
        return d


class OfertaForm(forms.ModelForm):
    """Formulario del empleador. Ubicación: cualquier distrito del Perú."""

    class Meta:
        model = Oferta
        fields = ["titulo", "rubro", "distrito", "referencia", "tipo_contrato", "tipos_empleo",
                  "jornada", "horario", "sueldo_monto", "sueldo", "vacantes", "descripcion", "requisitos", "nivel",
                  "nivel_estudios", "experiencia_minima", "requiere_cv", "requiere_titulo",
                  "requiere_certificados", "requiere_experiencia", "correo_contacto", "contacto_whatsapp",
                  "fecha_vencimiento"]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 4}),
            "requisitos": forms.Textarea(attrs={"rows": 3}),
            "fecha_vencimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.initial.setdefault("fecha_vencimiento", timezone.localdate() + timedelta(days=30))
        configurar_ubigeo(self, self.instance.distrito if self.instance.pk and self.instance.distrito_id else None)
        self.fields["tipos_empleo"].widget = forms.CheckboxSelectMultiple(attrs={"class": "casillas"})
        self.fields["tipos_empleo"].queryset = TipoEmpleo.objects.all()
        self.fields["tipos_empleo"].required = True
        self.fields["tipos_empleo"].help_text = "Marca todos los que correspondan."
        self.fields["rubro"].choices = [("", "Elige la categoría")] + RUBROS
        self.fields["nivel"].widget = forms.RadioSelect(choices=Oferta.Nivel.choices, attrs={"data-nivel": "1"})
        self.fields["nivel"].label = "¿Qué tipo de puesto es?"
        self.fields["nivel"].required = False  # si no se elige, se trata como operativo
        for campo in ("requiere_cv", "requiere_titulo", "requiere_certificados", "requiere_experiencia"):
            self.fields[campo].widget.attrs["data-requisito"] = campo
        self.fields["requiere_cv"].help_text = ("Profesional o técnico: el CV viene marcado. Operativo: no se pide CV "
                                                 "ni título, salvo que tú lo marques.")
        self.fields["jornada"].choices = [("", "Elige la jornada")] + JORNADAS
        self.fields["nivel_estudios"].required = False
        self.fields["titulo"].label = "Nombre del puesto"
        self.fields["rubro"].label = "Categoría"
        self.fields["tipo_contrato"].label = "Tipo de contrato"
        self.fields["tipos_empleo"].label = "Condiciones del empleo"
        self.fields["sueldo_monto"].widget.attrs.update({"min": 0, "step": 10, "placeholder": "Ej.: 1300"})
        self.fields["sueldo"].widget.attrs["placeholder"] = "Ej.: + propinas"
        self.fields["horario"].widget.attrs["placeholder"] = "Lunes a sábado, 8:00 a. m. a 4:00 p. m."
        self.fields["referencia"].label = "Dirección o referencia"

    # Grupos del formulario de publicación (se muestran como secciones cortas)
    SECCIONES = [
        ("1. El puesto", ["titulo", "rubro", "nivel", "descripcion", "vacantes"]),
        ("2. Requisitos y documentos", ["requisitos", "nivel_estudios", "experiencia_minima", "requiere_cv",
                                        "requiere_titulo", "requiere_certificados", "requiere_experiencia"]),
        ("3. Salario y horario", ["sueldo_monto", "sueldo", "horario", "jornada", "tipo_contrato", "tipos_empleo"]),
        ("4. Ubicación y contacto", ["departamento", "provincia", "distrito", "referencia", "correo_contacto",
                                     "contacto_whatsapp", "fecha_vencimiento"]),
    ]

    def secciones(self):
        usados = set()
        for titulo, campos in self.SECCIONES:
            presentes = [self[c] for c in campos if c in self.fields]
            usados.update(c for c in campos if c in self.fields)
            yield titulo, presentes
        resto = [self[c] for c in self.fields if c not in usados and not self[c].is_hidden]
        if resto:
            yield "Otros datos", resto


    def clean_fecha_vencimiento(self):
        fecha = self.cleaned_data["fecha_vencimiento"]
        hoy = timezone.localdate()
        if fecha < hoy:
            raise forms.ValidationError("La fecha de vencimiento no puede estar en el pasado.")
        if fecha > hoy + timedelta(days=MAX_DIAS_VIGENCIA):
            raise forms.ValidationError(f"Una oferta puede estar vigente como máximo {MAX_DIAS_VIGENCIA} días.")
        return fecha

    def clean_nivel(self):
        return self.cleaned_data.get("nivel") or Oferta.Nivel.OPERATIVO

    def clean_nivel_estudios(self):
        return self.cleaned_data.get("nivel_estudios") or "sin_requisito"

    def clean(self):
        datos = super().clean()
        texto = f"{datos.get('descripcion', '')} {datos.get('requisitos', '')}".lower()
        sospechosas = ["pago por inscripción", "pagar inscripción", "depósito previo", "deposito previo", "costo de postulación"]
        if any(p in texto for p in sospechosas):
            raise forms.ValidationError("No se permiten ofertas que cobren a los postulantes.")
        discriminatorias = ["buena presencia", "señorita", "solo varones", "solo mujeres", "sexo masculino",
                            "sexo femenino", "soltera", "soltero", "tez clara", "sin hijos"]
        encontradas = [p for p in discriminatorias if p in texto]
        if encontradas:
            raise forms.ValidationError(
                "La oferta contiene requisitos discriminatorios (" + ", ".join(encontradas) + "). "
                "La Ley N.° 26772 prohíbe pedir requisitos por sexo, apariencia, estado civil u otros similares."
            )
        return datos


class OfertaExternaForm(OfertaForm):
    """Formulario del moderador para registrar ofertas vistas en Facebook, WhatsApp o avisos físicos."""

    class Meta(OfertaForm.Meta):
        fields = ["fuente", "fuente_detalle", "enlace_fuente", "fecha_publicacion_original",
                  "nombre_empleador"] + OfertaForm.Meta.fields
        widgets = {**OfertaForm.Meta.widgets,
                   "fecha_publicacion_original": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nombre_empleador"].required = True
        self.fields["nombre_empleador"].label = "Empleador (como aparece en el aviso)"
        self.fields["fuente"].choices = [("", "Elige el origen")] + [c for c in FUENTES if c[0] != "plataforma"]
        self.fields["fuente"].initial = ""

    def clean(self):
        datos = super().clean()
        fuente, enlace, detalle = datos.get("fuente"), datos.get("enlace_fuente"), datos.get("fuente_detalle")
        if fuente in ("empleos_peru", "computrabajo", "bumeran", "indeed", "linkedin", "web") and not enlace:
            self.add_error("enlace_fuente", "Para ofertas tomadas de una página web, pega el enlace de la publicación.")
        if fuente in ("facebook", "whatsapp", "aviso_fisico", "convocatoria", "bolsa_univ") and not detalle:
            self.add_error("fuente_detalle", "Indica el nombre del grupo, el lugar del aviso o la entidad.")
        f = datos.get("fecha_publicacion_original")
        if f and f > timezone.localdate():
            self.add_error("fecha_publicacion_original", "La fecha no puede ser futura.")
        return datos


class PostulacionForm(forms.Form):
    """Se adapta a la oferta: un puesto operativo pide lo básico; uno profesional o técnico pide los documentos
    que marcó el empleador. Lo que el postulante ya tiene guardado (correo, celular, CV…) no se le vuelve a pedir."""

    def __init__(self, *args, oferta=None, usuario=None, **kwargs):
        from cuentas.documentos import CampoPDF
        from cuentas.models import PerfilJoven, validar_whatsapp
        super().__init__(*args, **kwargs)
        self.oferta, self.usuario = oferta, usuario
        perfil = getattr(usuario, "perfil", None) if usuario is not None and usuario.is_authenticated else None
        self.perfil = perfil
        f = self.fields
        f["correo"] = forms.EmailField(label="Correo para recibir la respuesta", required=True,
                                       initial=getattr(usuario, "email", "") or "")
        f["celular"] = forms.CharField(label="Celular", max_length=9, validators=[validar_whatsapp],
                                       initial=getattr(usuario, "whatsapp", "") or "",
                                       widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "9XXXXXXXX"}))
        if not oferta.es_profesional:
            f["disponibilidad"] = forms.ChoiceField(label="Disponibilidad de horario",
                                                    choices=[("", "Elige una opción")] + PerfilJoven.Disponibilidad.choices,
                                                    initial=getattr(perfil, "disponibilidad", ""))
        elif perfil is None or not perfil.formacion.strip():
            f["formacion"] = forms.CharField(label="Tu formación", widget=forms.Textarea(attrs={"rows": 2}),
                                             help_text="Ej.: Contabilidad – UNA Puno (egresado 2025)")
        f["experiencia"] = forms.CharField(
            label="Experiencia laboral" + ("" if oferta.requiere_experiencia else " (si tienes)"),
            required=oferta.requiere_experiencia, initial=getattr(perfil, "experiencia", ""),
            widget=forms.Textarea(attrs={"rows": 2, "maxlength": 1500}),
            help_text="Puestos, lugares y tiempo. Ej.: Mozo – Restaurante X (2025, 6 meses)")
        self.documentos_guardados = {}
        for tipo, requerido, etiqueta in [("cv", oferta.requiere_cv, "CV actualizado"),
                                          ("titulo", oferta.requiere_titulo, "Constancia de egresado o título"),
                                          ("certificados", oferta.requiere_certificados, "Certificados")]:
            guardado = perfil.documento_actual(tipo) if perfil else None
            if requerido or (oferta.es_profesional and tipo == "cv"):
                self.documentos_guardados[tipo] = guardado
                ayuda = (f"Ya tienes guardado «{guardado.nombre_archivo}». Sube otro solo si quieres cambiarlo."
                         if guardado else "Solo PDF, máximo 5 MB.")
                f[tipo] = CampoPDF(label=f"{etiqueta} (PDF)", required=bool(requerido and not guardado), help_text=ayuda)
        f["mensaje"] = forms.CharField(label="Mensaje al empleador", required=False, max_length=500,
                                       widget=forms.Textarea(attrs={"rows": 2, "maxlength": 500,
                                                                    "placeholder": "Opcional: por qué te interesa el puesto"}))

    def clean(self):
        from cuentas.models import Usuario
        d = super().clean()
        u = self.usuario
        if d.get("correo") and Usuario.objects.filter(email__iexact=d["correo"]).exclude(pk=u.pk).exists():
            self.add_error("correo", "Ese correo ya está registrado en otra cuenta.")
        if d.get("celular") and Usuario.objects.filter(whatsapp=d["celular"]).exclude(pk=u.pk).exists():
            self.add_error("celular", "Ese número ya está registrado en otra cuenta.")
        return d


class ReporteForm(forms.ModelForm):
    class Meta:
        model = Reporte
        fields = ["motivo", "detalle"]


class RespuestaForm(forms.Form):
    """Respuesta del empleador a una postulación: aceptar, rechazar o citar a entrevista."""
    accion = forms.ChoiceField(choices=[("aceptar", "Aceptar"), ("rechazar", "Rechazar"), ("entrevista", "Solicitar entrevista")])
    mensaje = forms.CharField(label="Mensaje para el postulante", required=False, max_length=1000,
                              widget=forms.Textarea(attrs={"rows": 3, "maxlength": 1000}))
    fecha = forms.DateField(label="Fecha", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    hora = forms.TimeField(label="Hora", required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    modalidad = forms.ChoiceField(label="Modalidad", required=False, choices=[
        ("presencial", "Presencial"), ("virtual", "Virtual (videollamada)"), ("telefonica", "Por teléfono")])
    lugar = forms.CharField(label="Lugar o enlace", required=False, max_length=200,
                            help_text="Dirección, enlace de la videollamada o número desde el que llamarás.")

    def clean(self):
        d = super().clean()
        if d.get("accion") == "entrevista":
            for campo in ("fecha", "hora", "modalidad"):
                if not d.get(campo):
                    self.add_error(campo, "Obligatorio para la entrevista.")
            if d.get("modalidad") in ("presencial", "virtual") and not d.get("lugar"):
                self.add_error("lugar", "Indica la dirección o el enlace.")
            if d.get("fecha") and d["fecha"] < timezone.localdate():
                self.add_error("fecha", "La fecha ya pasó.")
        return d
