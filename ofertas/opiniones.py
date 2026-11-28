"""Opiniones y experiencias de los postulantes sobre los procesos de selección (moderadas)."""
import re

from django import forms
from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from cuentas.models import Empresa
from cuentas.permisos import solo
from gestion.models import notificar, registrar
from .models import Opinion

# Revisión automática: datos personales o lenguaje ofensivo -> la opinión espera a un moderador.
DATOS_PERSONALES = [
    (r"\b9\d{8}\b", "incluye un número de celular"),
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "incluye un correo electrónico"),
    (r"\b\d{8}\b", "incluye un número que parece DNI"),
    (r"\b(dni|direcci[oó]n|vive en)\b", "podría incluir datos personales"),
]
OFENSIVO = r"\b(idiota|imb[eé]cil|est[uú]pid[oa]|ladr[oó]n(es)?|estafador(es)?|mierda|cojud[oa]|huev[oó]n|ctm)\b"


def revisar_texto(texto):
    t = texto.lower()
    motivos = [m for patron, m in DATOS_PERSONALES if re.search(patron, t)]
    if re.search(OFENSIVO, t):
        motivos.append("tiene lenguaje ofensivo o acusaciones")
    return motivos


class OpinionForm(forms.ModelForm):
    calificacion = forms.TypedChoiceField(label="Calificación", coerce=int, widget=forms.RadioSelect,
                                          choices=[(5, "★★★★★ Excelente"), (4, "★★★★ Buena"), (3, "★★★ Regular"),
                                                   (2, "★★ Mala"), (1, "★ Muy mala")])

    class Meta:
        model = Opinion
        fields = ["empresa", "calificacion", "texto"]
        labels = {"empresa": "Empleador", "texto": "Cuéntanos cómo fue el proceso"}
        widgets = {"texto": forms.Textarea(attrs={"rows": 3, "maxlength": 800,
                                                  "placeholder": "Ej.: me respondieron rápido, la entrevista fue puntual…"})}
        help_texts = {"texto": "No escribas nombres, teléfonos, DNI ni datos de otras personas."}

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo puede opinar sobre empleadores a los que postuló y de los que aún no opinó.
        ids = usuario.postulaciones.values_list("oferta__empresa_id", flat=True)
        ya = usuario.opiniones.values_list("empresa_id", flat=True)
        self.fields["empresa"].queryset = Empresa.objects.filter(pk__in=ids).exclude(pk__in=ya).order_by("nombre")
        self.fields["empresa"].empty_label = "Elige el empleador"

    def clean_texto(self):
        texto = self.cleaned_data["texto"].strip()
        if len(texto.split()) < 5:
            raise forms.ValidationError("Escribe al menos una oración (5 palabras o más).")
        return texto


def opiniones(request):
    if not request.user.is_authenticated:
        return redirect(f"{reverse('cuentas:ingreso_dni')}?next={request.path}")
    publicadas = Opinion.objects.filter(estado=Opinion.Estado.APROBADA).select_related("empresa", "autor")
    empresa_id = request.GET.get("empresa")
    if empresa_id and empresa_id.isdigit():
        publicadas = publicadas.filter(empresa_id=empresa_id)
    resumen = (Empresa.objects.filter(opiniones__estado=Opinion.Estado.APROBADA)
               .annotate(promedio=Avg("opiniones__calificacion", filter=Q(opiniones__estado="aprobada")),
                         total=Count("opiniones", filter=Q(opiniones__estado="aprobada")))
               .order_by("-total", "nombre"))
    form = None
    mias = []
    if request.user.es_joven:
        form = OpinionForm(request.POST or None, usuario=request.user)
        mias = request.user.opiniones.select_related("empresa")
        if request.method == "POST" and form.is_valid():
            op = form.save(commit=False)
            op.autor = request.user
            motivos = revisar_texto(op.texto)
            if motivos:
                op.estado, op.motivo = Opinion.Estado.PENDIENTE, ("Revisión automática: " + "; ".join(motivos))[:200]
            else:
                op.estado, op.motivo = Opinion.Estado.APROBADA, "Revisión automática: sin datos personales ni lenguaje ofensivo."
            op.save()
            registrar(request.user, "Escribió una opinión", op.empresa, op.get_estado_display())
            if op.estado == Opinion.Estado.PENDIENTE:
                from cuentas.models import Usuario
                for mod in Usuario.objects.filter(rol="moderador", is_active=True):
                    notificar(mod, f"Opinión pendiente de revisión sobre {op.empresa.nombre}.", reverse("ofertas:moderar_opiniones"))
                messages.info(request, "Gracias. Tu opinión será revisada por un moderador antes de publicarse.")
            else:
                messages.success(request, "¡Gracias! Tu opinión ya está publicada.")
            return redirect("ofertas:opiniones")
    return render(request, "ofertas/opiniones.html", {"publicadas": publicadas[:50], "resumen": resumen, "form": form,
                                                      "mias": mias, "empresa_id": empresa_id})


@solo("moderador")
def moderar_opiniones(request):
    return render(request, "ofertas/moderar_opiniones.html", {
        "pendientes": Opinion.objects.filter(estado="pendiente").select_related("empresa", "autor"),
        "recientes": Opinion.objects.exclude(estado="pendiente").select_related("empresa", "autor")[:30]})


@require_POST
@solo("moderador")
def decidir_opinion(request, pk):
    op = get_object_or_404(Opinion, pk=pk)
    aprobar = request.POST.get("accion") == "aprobar"
    op.estado = Opinion.Estado.APROBADA if aprobar else Opinion.Estado.RECHAZADA
    op.motivo = ("Aprobada por un moderador" if aprobar else "No publicada por un moderador")[:200]
    op.save(update_fields=["estado", "motivo"])
    registrar(request.user, "Moderó opinión", op.empresa, op.get_estado_display())
    notificar(op.autor, f"Tu opinión sobre {op.empresa.nombre} " + ("fue publicada." if aprobar else "no fue publicada."),
              reverse("ofertas:opiniones"))
    messages.success(request, f"Opinión {op.get_estado_display().lower()}.")
    return redirect("ofertas:moderar_opiniones")
