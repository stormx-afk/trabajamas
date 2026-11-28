from datetime import timedelta

from django import forms
from django.utils import timezone

from .catalogos import JORNADAS, RUBROS, TIPOS_CONTRATO, TIPOS_EMPLEO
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


class OfertaForm(UbigeoMixin, forms.ModelForm):
    """Formulario del empleador."""

    departamento = forms.ChoiceField(label="Región o departamento")
    provincia = forms.ChoiceField()

    class Meta:
        model = Oferta
        fields = ["titulo", "rubro", "departamento", "provincia", "distrito", "zona", "tipo_contrato", "tipos_empleo",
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
        # Ubicación: por defecto Puno; al editar, la de la oferta
        distrito = self.instance.distrito if self.instance.pk and self.instance.distrito_id else None
        dep = self.data.get("departamento") if self.data else (distrito.provincia.departamento_id if distrito else "21")
        prov = self.data.get("provincia") if self.data else (distrito.provincia_id if distrito else "2101")
        self.initial.setdefault("departamento", dep)
        self.initial.setdefault("provincia", prov)
        self.preparar_ubigeo(dep, prov, requerido=True)
        self.fields["distrito"] = forms.ModelChoiceField(
            queryset=Distrito.objects.filter(provincia_id=prov) if prov else Distrito.objects.none(),
            empty_label="Elige el distrito", widget=forms.Select(attrs={"data-ubigeo": "distrito"}))
        self.fields["tipos_empleo"].widget = forms.CheckboxSelectMultiple(attrs={"class": "casillas"})
        self.fields["tipos_empleo"].queryset = TipoEmpleo.objects.all()
        self.fields["tipos_empleo"].required = True
        self.fields["tipos_empleo"].help_text = "Marca todos los que correspondan."
        self.fields["rubro"].choices = [("", "Elige el rubro")] + RUBROS
        self.fields["jornada"].choices = [("", "Elige la jornada")] + JORNADAS
        if "zona" in self.fields:
            self.fields["zona"].choices = [("", "Sin indicar")] + list(self.fields["zona"].choices)[1:]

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
        fields = ["fuente", "enlace_fuente", "nombre_empleador"] + OfertaForm.Meta.fields

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fuente"].choices = [c for c in self.fields["fuente"].choices if c[0] != "plataforma"]
        self.fields["nombre_empleador"].required = True
        self.fields["nombre_empleador"].label = "Empleador (como aparece en el aviso)"


class PostulacionForm(forms.ModelForm):
    class Meta:
        model = Postulacion
        fields = ["mensaje"]
        widgets = {"mensaje": forms.Textarea(attrs={"rows": 3, "placeholder": "Opcional: cuéntale al empleador por qué te interesa."})}


class ReporteForm(forms.ModelForm):
    class Meta:
        model = Reporte
        fields = ["motivo", "detalle"]
