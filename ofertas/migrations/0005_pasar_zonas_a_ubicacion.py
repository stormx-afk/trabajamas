"""Los barrios de Puno de la versión 1 pasan a: distrito (perfil) y texto de referencia (oferta)."""
from django.db import migrations


def migrar(apps, schema_editor):
    from ofertas.catalogos import ZONAS
    nombres = dict(ZONAS)
    PerfilJoven = apps.get_model("cuentas", "PerfilJoven")
    Oferta = apps.get_model("ofertas", "Oferta")
    for p in PerfilJoven.objects.exclude(zona="").filter(distrito__isnull=True):
        if p.zona != "remoto":
            p.distrito_id = "211101" if p.zona == "juliaca" else "210101"
            p.save(update_fields=["distrito"])
    for o in Oferta.objects.exclude(zona="").filter(referencia=""):
        if o.zona not in ("juliaca", "otra"):
            o.referencia = nombres.get(o.zona, "")
            o.save(update_fields=["referencia"])


class Migration(migrations.Migration):
    dependencies = [
        ("ofertas", "0004_alcance_nacional"),
        ("cuentas", "0004_alcance_nacional"),
    ]
    operations = [migrations.RunPython(migrar, migrations.RunPython.noop)]
