import csv
from datetime import timedelta

from django.contrib import messages
from django.db.models import Count
from django.db.models.functions import TruncWeek
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.models import Empresa, PerfilJoven, Usuario
from cuentas.permisos import solo
from ofertas.forms import OfertaExternaForm
from ofertas.models import Oferta, Postulacion, Reporte
from .models import RegistroAuditoria, registrar


@solo("moderador")
def panel(request):
    return render(request, "gestion/panel.html", {
        "pendientes": Oferta.objects.filter(estado=Oferta.Estado.REVISION).select_related("empresa"),
        "empresas": Empresa.objects.filter(verificada=False).select_related("usuario"),
        "reportes": Reporte.objects.filter(atendido=False).select_related("oferta"),
    })


@require_POST
@solo("moderador")
def revisar_oferta(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk)
    accion = request.POST.get("accion")
    oferta.revisado_por, oferta.fecha_revision = request.user, timezone.now()
    if accion == "aprobar":
        oferta.estado, oferta.motivo_rechazo = Oferta.Estado.PUBLICADA, ""
        messages.success(request, f"Oferta «{oferta.titulo}» publicada.")
    elif accion == "rechazar":
        oferta.estado = Oferta.Estado.RECHAZADA
        oferta.motivo_rechazo = request.POST.get("motivo", "")[:200] or "No cumple las reglas de publicación."
        messages.warning(request, f"Oferta «{oferta.titulo}» rechazada.")
    else:
        return redirect("gestion:panel")
    oferta.save()
    registrar(request.user, "Aprobó oferta" if accion == "aprobar" else "Rechazó oferta", oferta, oferta.motivo_rechazo)
    return redirect(request.POST.get("volver") or "gestion:panel")


@require_POST
@solo("moderador")
def verificar_empresa(request, pk):
    empresa = get_object_or_404(Empresa, pk=pk)
    empresa.verificada, empresa.verificada_por, empresa.fecha_verificacion = True, request.user, timezone.now()
    empresa.save()
    registrar(request.user, "Verificó empresa", empresa)
    messages.success(request, f"{empresa.nombre} verificada.")
    return redirect("gestion:panel")


@require_POST
@solo("moderador")
def bloquear_usuario(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk, is_staff=False)
    usuario.is_active = False
    usuario.save(update_fields=["is_active"])
    Oferta.objects.filter(empresa__usuario=usuario, estado=Oferta.Estado.PUBLICADA).update(estado=Oferta.Estado.CERRADA)
    registrar(request.user, "Bloqueó cuenta", usuario)
    messages.warning(request, f"Cuenta de {usuario} bloqueada y sus ofertas cerradas.")
    return redirect("gestion:panel")


@require_POST
@solo("moderador")
def atender_reporte(request, pk):
    rep = get_object_or_404(Reporte, pk=pk)
    if request.POST.get("accion") == "retirar":
        rep.oferta.estado = Oferta.Estado.CERRADA
        rep.oferta.save(update_fields=["estado"])
        registrar(request.user, "Retiró oferta reportada", rep.oferta, rep.get_motivo_display())
    rep.atendido = True
    rep.save(update_fields=["atendido"])
    registrar(request.user, "Atendió reporte", rep.oferta)
    messages.success(request, "Reporte atendido.")
    return redirect("gestion:panel")


@solo("moderador")
def registrar_externa(request):
    """Carga rápida de ofertas vistas en Facebook, WhatsApp o avisos frente a la riel."""
    form = OfertaExternaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        o = form.save(commit=False)
        o.creado_por = request.user
        o.estado = Oferta.Estado.PUBLICADA
        o.revisado_por, o.fecha_revision = request.user, timezone.now()
        o.save()
        form.save_m2m()
        registrar(request.user, "Registró oferta externa", o, o.get_fuente_display())
        messages.success(request, "Oferta registrada y publicada.")
        return redirect("gestion:registrar_externa")
    return render(request, "gestion/registrar_externa.html", {"form": form})


def _indicadores():
    hoy = timezone.localdate()
    jovenes = PerfilJoven.objects.all()
    completos = sum(1 for p in jovenes if p.completo)
    total_post = Postulacion.objects.count()
    con_resultado = Postulacion.objects.filter(estado__in=["entrevista", "seleccionada"]).values("joven").distinct().count()
    revisadas = Oferta.objects.exclude(estado=Oferta.Estado.REVISION).exclude(revisado_por=None).count()
    no_pendientes = Oferta.objects.exclude(estado=Oferta.Estado.REVISION).count()
    return [
        ("Indicador 1", "Jóvenes registrados con perfil completo", completos, f"de {jovenes.count()} registrados"),
        ("Indicador 2", "Empleadores verificados", Empresa.objects.filter(verificada=True).count(),
         f"de {Empresa.objects.count()} registrados"),
        ("Indicador 3", "Ofertas publicadas y vigentes", Oferta.objects.vigentes().count(),
         f"{Oferta.objects.vigentes().filter(tipo_contrato='empleo').count()} empleos · "
         f"{Oferta.objects.vigentes().exclude(tipo_contrato='empleo').count()} prácticas"),
        ("Indicador 4", "Postulaciones realizadas", total_post, ""),
        ("Indicador 5", "Jóvenes citados a entrevista o seleccionados", con_resultado,
         f"{(con_resultado / jovenes.count() * 100) if jovenes.count() else 0:.0f} % de los registrados"),
        ("Indicador 6", "Ofertas revisadas antes de publicarse",
         f"{(revisadas / no_pendientes * 100) if no_pendientes else 100:.0f} %", "meta: 100 %"),
        ("Alerta", "Ofertas que vencen en los próximos 7 días",
         Oferta.objects.vigentes().filter(fecha_vencimiento__lte=hoy + timedelta(days=7)).count(), ""),
    ]


def _por_semana(semanas=8):
    desde = timezone.now() - timedelta(weeks=semanas)
    def contar(qs, campo):
        return {r["s"].date(): r["n"] for r in qs.filter(**{f"{campo}__gte": desde})
                .annotate(s=TruncWeek(campo)).values("s").annotate(n=Count("id"))}
    jov = contar(Usuario.objects.filter(rol="joven"), "date_joined")
    ofe = contar(Oferta.objects.filter(estado__in=["publicada", "cerrada"]), "creada")
    pos = contar(Postulacion.objects.all(), "creada")
    lunes = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
    filas = []
    for i in range(semanas - 1, -1, -1):
        s = lunes - timedelta(weeks=i)
        filas.append({"semana": s, "jovenes": jov.get(s, 0), "ofertas": ofe.get(s, 0), "postulaciones": pos.get(s, 0)})
    return filas


@solo("moderador")
def reportes(request):
    """Indicadores del capítulo IX y reporte semanal (RF7)."""
    semanas = _por_semana()
    maximo = max([max(f["jovenes"], f["ofertas"], f["postulaciones"]) for f in semanas] + [1])
    fuentes = Oferta.objects.vigentes().values("fuente").annotate(n=Count("id")).order_by("-n")
    from ofertas.catalogos import FUENTES, RUBROS
    nombres_fuente, nombres_rubro = dict(FUENTES), dict(RUBROS)
    rubros = Oferta.objects.vigentes().values("rubro").annotate(n=Count("id")).order_by("-n")
    return render(request, "gestion/reportes.html", {
        "indicadores": _indicadores(), "semanas": semanas, "maximo": maximo,
        "fuentes": [(nombres_fuente[f["fuente"]], f["n"]) for f in fuentes],
        "rubros": [(nombres_rubro[r["rubro"]], r["n"]) for r in rubros],
    })


@solo("moderador")
def exportar_csv(request):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="reporte_semanal_trabajamas.csv"'
    resp.write("﻿")  # para que Excel muestre bien las tildes
    w = csv.writer(resp)
    w.writerow(["Semana (lunes)", "Jóvenes nuevos", "Ofertas publicadas", "Postulaciones"])
    for f in _por_semana():
        w.writerow([f["semana"].strftime("%d/%m/%Y"), f["jovenes"], f["ofertas"], f["postulaciones"]])
    w.writerow([])
    w.writerow(["N.°", "Indicador", "Valor", "Detalle"])
    for fila in _indicadores():
        w.writerow(fila)
    registrar(request.user, "Exportó reporte", "CSV semanal")
    return resp


@solo("moderador")
def auditoria(request):
    return render(request, "gestion/auditoria.html",
                  {"registros": RegistroAuditoria.objects.select_related("usuario")[:200]})
