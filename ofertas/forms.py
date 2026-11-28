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


class FiltroForm(UbigeoMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "Ej.: mesero, ventas, Excel", "type": "search"}))
    departamento = forms.ChoiceField(label="Región o departamento", required=False)
    provincia = forms.ChoiceField(required=False)
    distrito = forms.ChoiceField(required=False)
    rubro = forms.ChoiceField(label="Rubro laboral", choices=[("", "Todos los rubros")] + RUBROS, required=False)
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
                  "jornada", "sueldo", "vacantes", "descripcion", "requisitos", "contacto_whatsapp", "fecha_vencimiento"]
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
        self.fields["rubro"].choices = [("", "Elige el rubro")] + RUBROS
        self.fields["jornada"].choices = [("", "Elige la jornada")] + JORNADAS


    def clean_fecha_vencimiento(self):
        fecha = self.cleaned_data["fecha_vencimiento"]
        hoy = timezone.localdate()
        if fecha < hoy:
            raise forms.ValidationError("La fecha de vencimiento no puede estar en el pasado.")
        if fecha > hoy + timedelta(days=MAX_DIAS_VIGENCIA):
            raise forms.ValidationError(f"Una oferta puede estar vigente como máximo {MAX_DIAS_VIGENCIA} días.")
        return fecha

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


class PostulacionForm(forms.ModelForm):
    class Meta:
        model = Postulacion
        fields = ["mensaje"]
        widgets = {"mensaje": forms.Textarea(attrs={"rows": 3, "placeholder": "Opcional: cuéntale al empleador por qué te interesa."})}


class ReporteForm(forms.ModelForm):
    class Meta:
        model = Reporte
        fields = ["motivo", "detalle"]
