import re

from django.db import migrations


def llenar(apps, schema_editor):
    """Las ofertas anteriores tenían el sueldo solo como texto («S/ 1,300 mensual»). Si es mensual,
    se copia el monto al nuevo campo numérico para que funcione el filtro por salario."""
    Oferta = apps.get_model("ofertas", "Oferta")
    for o in Oferta.objects.filter(sueldo_monto__isnull=True).exclude(sueldo=""):
        texto = o.sueldo.lower()
        if any(p in texto for p in ("día", "dia", "hora", "salida", "a tratar")):
            continue
        m = re.search(r"s/\s*([\d.,]+)", texto)
        if m:
            numero = int(re.sub(r"[.,]", "", m.group(1).split(".")[0]) or 0)
            if 300 <= numero <= 30000:
                o.sueldo_monto = numero
                o.save(update_fields=["sueldo_monto"])


class Migration(migrations.Migration):
    dependencies = [("ofertas", "0010_campos_demo_y_opiniones")]
    operations = [migrations.RunPython(llenar, migrations.RunPython.noop)]
