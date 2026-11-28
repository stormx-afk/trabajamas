from datetime import timedelta

from django import forms
from django.utils import timezone

from .catalogos import JORNADAS, RUBROS, TIPOS_CONTRATO, ZONAS
from .models import Oferta, Postulacion, Reporte

MAX_DIAS_VIGENCIA = 60


class FiltroForm(forms.Form):
    q = forms.CharField(label="Buscar", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "Ej.: mesero, ventas, Excel"}))
    rubro = forms.ChoiceField(choices=[("", "Todos los rubros")] + RUBROS, required=False)
    zona = forms.ChoiceField(choices=[("", "Todas las zonas")] + ZONAS, required=False)
    tipo = forms.ChoiceField(label="Tipo", choices=[("", "Empleo y prácticas")] + TIPOS_CONTRATO, required=False)
    jornada = forms.ChoiceField(choices=[("", "Cualquier jornada")] + JORNADAS, required=False)


class OfertaForm(forms.ModelForm):
    """Formulario del empleador."""

    class Meta:
        model = Oferta
        fields = ["titulo", "rubro", "zona", "tipo_contrato", "jornada", "sueldo", "vacantes",
                  "descripcion", "requisitos", "contacto_whatsapp", "fecha_vencimiento"]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 4}),
            "requisitos": forms.Textarea(attrs={"rows": 3}),
            "fecha_vencimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.initial.setdefault("fecha_vencimiento", timezone.localdate() + timedelta(days=30))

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
