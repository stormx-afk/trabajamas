"""Ofertas ya publicadas: si son 'profesional' o 'técnico', pasan a nivel profesional y piden CV."""
from django.db import migrations


def asignar(apps, schema_editor):
    Oferta = apps.get_model("ofertas", "Oferta")
    for o in Oferta.objects.all():
        if o.tipos_empleo.filter(codigo__in=["profesional", "tecnico"]).exists() or o.tipo_contrato == "practica_pro":
            o.nivel, o.requiere_cv = "profesional", True
            o.save(update_fields=["nivel", "requiere_cv"])


class Migration(migrations.Migration):
    dependencies = [("ofertas", "0008_documentos_y_respuestas")]
    operations = [migrations.RunPython(asignar, migrations.RunPython.noop)]
