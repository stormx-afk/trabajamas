"""Carga la base de ubicaciones del Perú (ubigeo INEI) y los tipos de empleo,
y convierte los datos de la versión 1 (rubros y jornadas anteriores) a los nuevos catálogos."""
import csv
from pathlib import Path

from django.db import migrations

ARCHIVO = Path(__file__).resolve().parent.parent / "datos" / "ubigeo_inei.csv"


def cargar(apps, schema_editor):
    from ofertas.catalogos import JORNADAS_ANTERIORES, RUBROS_ANTERIORES, TIPOS_EMPLEO

    Departamento = apps.get_model("ofertas", "Departamento")
    Provincia = apps.get_model("ofertas", "Provincia")
    Distrito = apps.get_model("ofertas", "Distrito")
    TipoEmpleo = apps.get_model("ofertas", "TipoEmpleo")
    Oferta = apps.get_model("ofertas", "Oferta")
    Empresa = apps.get_model("cuentas", "Empresa")

    filas = list(csv.DictReader(ARCHIVO.open(encoding="utf-8")))
    Departamento.objects.bulk_create(
        [Departamento(codigo=f["codigo"], nombre=f["nombre"]) for f in filas if f["nivel"] == "departamento"],
        ignore_conflicts=True)
    Provincia.objects.bulk_create(
        [Provincia(codigo=f["codigo"], nombre=f["nombre"], departamento_id=f["padre"]) for f in filas if f["nivel"] == "provincia"],
        ignore_conflicts=True)
    Distrito.objects.bulk_create(
        [Distrito(codigo=f["codigo"], nombre=f["nombre"], provincia_id=f["padre"]) for f in filas if f["nivel"] == "distrito"],
        ignore_conflicts=True)

    for i, (codigo, nombre) in enumerate(TIPOS_EMPLEO):
        TipoEmpleo.objects.update_or_create(codigo=codigo, defaults={"nombre": nombre, "orden": i})

    # Datos de la versión 1
    for o in Oferta.objects.all():
        o.rubro = RUBROS_ANTERIORES.get(o.rubro, o.rubro)
        if o.jornada in JORNADAS_ANTERIORES:
            nueva, tipos = JORNADAS_ANTERIORES[o.jornada]
            o.jornada = nueva
            o.save()
            o.tipos_empleo.add(*tipos)
        if not o.distrito_id and o.zona != "remoto":
            o.distrito_id = "211101" if o.zona == "juliaca" else "210101"  # Juliaca o Puno
        o.save()
    for e in Empresa.objects.all():
        e.rubro = RUBROS_ANTERIORES.get(e.rubro, e.rubro)
        if not e.distrito_id:
            e.distrito_id = "211101" if e.zona == "juliaca" else "210101"
        e.save()


class Migration(migrations.Migration):
    dependencies = [
        ("ofertas", "0002_ubigeo_tipos_y_catalogos"),
        ("cuentas", "0003_ubigeo_tipos_y_catalogos"),
    ]
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
