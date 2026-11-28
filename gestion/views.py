import csv
from datetime import timedelta

from django.contrib import messages
from django.db.models import Count
from django.db.models.functions import TruncWeek
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.models import Empresa, PerfilJoven, Usuario
from cuentas.permisos import solo
from ofertas.forms import OfertaExternaForm, OfertaForm
from ofertas.models import Oferta, Postulacion, Reporte
from .models import Encuesta, Notificacion, RegistroAuditoria, notificar, registrar


DOMINIO_DEMO = "@demo.trabajamas"


def estadisticas_moderador():
    """Indicadores del panel del moderador. Todo se cuenta en la base de datos en el momento;
    los registros de demostración se cuentan aparte para que no se presenten como actividad real."""
    hoy = timezone.localdate()
    o = Oferta.objects.all()
    aprobadas = o.filter(estado=Oferta.Estado.PUBLICADA, revisado_por__isnull=False)
    rechazadas = o.filter(estado=Oferta.Estado.RECHAZADA)
    posts = Postulacion.objects.exclude(estado="retirada")
    demo_aprob = aprobadas.filter(revisado_por__email__endswith=DOMINIO_DEMO).count()
    # Postulantes de demostración: DNI ficticios que empiezan con 000000
    demo_posts = posts.filter(joven__documento__startswith="000000").count()
    return {
        "pendientes": o.filter(estado=Oferta.Estado.REVISION).count(),
        "pendientes_ocultas": o.filter(estado=Oferta.Estado.REVISION).exclude(ia_decision="aprobar").count(),
        "aprobadas": aprobadas.count(), "aprobadas_demo": demo_aprob,
        "rechazadas": rechazadas.count(),
        "postulaciones": posts.count(), "postulaciones_demo": demo_posts,
        "activas": o.filter(estado=Oferta.Estado.PUBLICADA, fecha_vencimiento__gte=hoy).count(),
        "revisadas_hoy": o.filter(fecha_revision__date=hoy, revisado_por__isnull=False)
                          .exclude(revisado_por__email__endswith=DOMINIO_DEMO).count(),
    }


@solo("moderador")
def panel(request):
    pendientes = (Oferta.objects.filter(estado=Oferta.Estado.REVISION)
                  .select_related("empresa", "distrito__provincia__departamento").order_by("enviada_en", "creada"))
    est = estadisticas_moderador()
    tope = max(est["aprobadas"], est["rechazadas"], est["pendientes"], 1)
    return render(request, "gestion/panel.html", {
        "pendientes": pendientes, "est": est,
        "pct_aprobadas": round(est["aprobadas"] * 100 / tope),
        "pct_rechazadas": round(est["rechazadas"] * 100 / tope),
        "pct_pendientes": round(est["pendientes"] * 100 / tope),
        "ultimas_revisadas": Oferta.objects.filter(revisado_por__isnull=False)
                             .select_related("revisado_por", "empresa").order_by("-fecha_revision")[:8],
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
        messages.success(request, f"Oferta «{oferta.titulo}» aprobada: ahora figura como CONFIRMADO y se puede postular.")
    elif accion == "rechazar":
        oferta.estado = Oferta.Estado.RECHAZADA
        oferta.motivo_rechazo = request.POST.get("motivo", "").strip()[:200] or "No cumple las reglas de publicación."
        messages.warning(request, f"Oferta «{oferta.titulo}» rechazada: ya no se muestra a los postulantes.")
    else:
        return redirect("gestion:panel")
    oferta.save()
    registrar(request.user, "Aprobó oferta" if accion == "aprobar" else "Rechazó oferta", oferta, oferta.motivo_rechazo)
    if oferta.empresa:
        if accion == "aprobar":
            notificar(oferta.empresa.usuario, f"Tu oferta «{oferta.titulo}» fue aprobada por el moderador: "
                      "ahora figura como CONFIRMADO y recibe postulaciones.",
                      oferta.get_absolute_url(), asunto="Tu oferta fue aprobada")
        else:
            notificar(oferta.empresa.usuario, f"Tu oferta «{oferta.titulo}» no fue aprobada: {oferta.motivo_rechazo} "
                      "Puedes corregirla y enviarla otra vez.", reverse("ofertas:panel_empleador"),
                      asunto="Tu oferta necesita cambios")
    from django.utils.http import url_has_allowed_host_and_scheme
    volver = request.POST.get("volver", "")
    if volver and url_has_allowed_host_and_scheme(volver, {request.get_host()}):
        return redirect(volver)
    return redirect("gestion:panel")


@require_POST
@solo("moderador")
def aprobar_varias(request):
    """Aprueba de una vez las ofertas pendientes marcadas (solo las que no tienen observaciones automáticas)."""
    ids = [int(x) for x in request.POST.getlist("ofertas") if x.isdigit()]
    ofertas = Oferta.objects.filter(pk__in=ids, estado=Oferta.Estado.REVISION, ia_decision="aprobar")
    n = 0
    for oferta in ofertas:
        oferta.estado, oferta.motivo_rechazo = Oferta.Estado.PUBLICADA, ""
        oferta.revisado_por, oferta.fecha_revision = request.user, timezone.now()
        oferta.save(update_fields=["estado", "motivo_rechazo", "revisado_por", "fecha_revision", "actualizada"])
        registrar(request.user, "Aprobó oferta", oferta, "Aprobación en grupo")
        if oferta.empresa:
            notificar(oferta.empresa.usuario, f"Tu oferta «{oferta.titulo}» fue aprobada por el moderador: "
                      "ahora figura como CONFIRMADO.", oferta.get_absolute_url(), asunto="Tu oferta fue aprobada")
        n += 1
    messages.success(request, f"{n} oferta(s) aprobada(s): ahora figuran como CONFIRMADO.")
    return redirect("gestion:panel")


@require_POST
@solo("moderador")
def verificar_empresa(request, pk):
    from django.utils.http import url_has_allowed_host_and_scheme
    empresa = get_object_or_404(Empresa, pk=pk)
    empresa.verificar(por=request.user)
    n = empresa.ofertas.filter(estado=Oferta.Estado.PUBLICADA).count()
    registrar(request.user, "Verificó empresa", empresa, f"{n} ofertas pasan a CONFIRMADO")
    notificar(empresa.usuario, f"Tu negocio fue validado. Tus ofertas ya figuran como CONFIRMADO y reciben postulaciones.",
              reverse("ofertas:panel_empleador"), asunto="Tu negocio fue validado en TRABAJA +")
    messages.success(request, f"{empresa.nombre} validado: {n} oferta(s) pasaron a CONFIRMADO.")
    siguiente = request.POST.get("next", "")
    if siguiente and url_has_allowed_host_and_scheme(siguiente, {request.get_host()}):
        return redirect(siguiente)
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
def clave_temporal(request, pk):
    """Para empleadores sin correo: el moderador verifica por teléfono y genera una contraseña temporal."""
    import secrets
    usuario = get_object_or_404(Usuario, pk=pk, rol="empleador")
    clave = "-".join(secrets.token_hex(2) for _ in range(3))  # p. ej. 3fa1-09bc-77e2
    usuario.set_password(clave)
    usuario.debe_cambiar_clave = True
    usuario.save(update_fields=["password", "debe_cambiar_clave"])
    registrar(request.user, "Generó contraseña temporal", usuario)
    messages.warning(request, f"Contraseña temporal para {usuario.empresa if hasattr(usuario, 'empresa') else usuario}: "
                              f"{clave} — Dísela por teléfono. Al ingresar, el sistema le pedirá crear una nueva. No se volverá a mostrar.")
    from django.utils.http import url_has_allowed_host_and_scheme
    volver = request.POST.get("volver", "")
    if volver and url_has_allowed_host_and_scheme(volver, {request.get_host()}):
        return redirect(volver)
    return redirect("gestion:panel")


@require_POST
@solo("moderador")
def aprobar_varias(request):
    """Aprueba de una vez las ofertas pendientes marcadas (solo las que no tienen observaciones automáticas)."""
    ids = [int(x) for x in request.POST.getlist("ofertas") if x.isdigit()]
    ofertas = Oferta.objects.filter(pk__in=ids, estado=Oferta.Estado.REVISION, ia_decision="aprobar")
    n = 0
    for oferta in ofertas:
        oferta.estado, oferta.motivo_rechazo = Oferta.Estado.PUBLICADA, ""
        oferta.revisado_por, oferta.fecha_revision = request.user, timezone.now()
        oferta.save(update_fields=["estado", "motivo_rechazo", "revisado_por", "fecha_revision", "actualizada"])
        registrar(request.user, "Aprobó oferta", oferta, "Aprobación en grupo")
        if oferta.empresa:
            notificar(oferta.empresa.usuario, f"Tu oferta «{oferta.titulo}» fue aprobada por el moderador: "
                      "ahora figura como CONFIRMADO.", oferta.get_absolute_url(), asunto="Tu oferta fue aprobada")
        n += 1
    messages.success(request, f"{n} oferta(s) aprobada(s): ahora figuran como CONFIRMADO.")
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
        ("Indicador 11", "Satisfacción de usuarios (4 o 5 de 5)",
         f"{_satisfaccion()['porcentaje']} %" if _satisfaccion()["total"] else "Sin respuestas",
         f"promedio {_satisfaccion()['promedio']}/5 · {_satisfaccion()['total']} respuesta(s) · meta: 80 %"),
        ("Alerta", "Ofertas que vencen en los próximos 7 días",
         Oferta.objects.vigentes().filter(fecha_vencimiento__lte=hoy + timedelta(days=7)).count(), ""),
    ]


def _satisfaccion():
    from django.db.models import Avg
    qs = Encuesta.objects.all()
    total = qs.count()
    if not total:
        return {"total": 0, "promedio": 0, "porcentaje": 0, "facilidad": 0, "recomiendan": 0}
    return {
        "total": total,
        "promedio": round(qs.aggregate(a=Avg("satisfaccion"))["a"], 1),
        "porcentaje": round(qs.filter(satisfaccion__gte=4).count() * 100 / total),
        "facilidad": round(qs.aggregate(a=Avg("facilidad"))["a"], 1),
        "recomiendan": round(qs.filter(recomendaria="si").count() * 100 / total),
    }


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
        "satisfaccion": _satisfaccion(), "comentarios": Encuesta.objects.exclude(comentario="")[:8],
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


@login_required
def avisos(request):
    lista = list(Notificacion.objects.filter(usuario=request.user)[:50])
    Notificacion.objects.filter(usuario=request.user, leida=False).update(leida=True)
    from .correo import correo_activo
    return render(request, "gestion/avisos.html", {"avisos": lista, "correo_activo": correo_activo()})


def ya_respondio(usuario):
    from datetime import timedelta as _td
    return Encuesta.objects.filter(usuario=usuario, creada__gte=timezone.now() - _td(days=30)).exists()


@login_required
def encuesta(request):
    """Encuesta corta de satisfacción (indicador 11). Una respuesta por usuario cada 30 días."""
    from .forms import EncuestaForm
    if ya_respondio(request.user):
        return render(request, "gestion/encuesta.html", {"ya_respondio": True})
    form = EncuestaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        e = form.save(commit=False)
        e.usuario, e.rol = request.user, request.user.rol
        e.save()
        registrar(request.user, "Respondió la encuesta", "Encuesta de satisfacción", f"Satisfacción {e.satisfaccion}/5")
        messages.success(request, "¡Gracias por tu opinión! Nos ayuda a mejorar TRABAJA +.")
        return redirect("ofertas:mis_postulaciones" if request.user.es_joven else
                        "ofertas:panel_empleador" if request.user.es_empleador else "portada")
    return render(request, "gestion/encuesta.html", {"form": form})


@solo("moderador")
def todas_las_ofertas(request):
    """Lista de todas las ofertas para buscar, revisar y editar."""
    from django.core.paginator import Paginator
    from django.db.models import Q
    q, estado = request.GET.get("q", "").strip(), request.GET.get("estado", "")
    ofertas = Oferta.objects.select_related("empresa", "distrito__provincia__departamento")
    if q:
        ofertas = ofertas.filter(Q(titulo__icontains=q) | Q(empresa__nombre__icontains=q) | Q(nombre_empleador__icontains=q))
    if estado in Oferta.Estado.values:
        ofertas = ofertas.filter(estado=estado)
    pagina = Paginator(ofertas, 25).get_page(request.GET.get("pagina"))
    return render(request, "gestion/ofertas.html", {"pagina": pagina, "q": q, "estado": estado,
                                                    "estados": Oferta.Estado.choices})


@solo("moderador")
def editar_oferta(request, pk):
    """El moderador corrige una oferta (por ejemplo, datos mal escritos) sin cambiar su estado."""
    oferta = get_object_or_404(Oferta, pk=pk)
    Formulario = OfertaForm if oferta.fuente == "plataforma" else OfertaExternaForm
    form = Formulario(request.POST or None, instance=oferta)
    if oferta.fuente != "plataforma":
        form.fields["fuente"].initial = oferta.fuente
    if request.method == "POST" and form.is_valid():
        o = form.save()
        registrar(request.user, "Editó oferta (moderador)", o)
        if o.empresa:
            notificar(o.empresa.usuario, f"Un moderador corrigió datos de tu oferta «{o.titulo}».", o.get_absolute_url())
        messages.success(request, "Cambios guardados.")
        return redirect(o)
    return render(request, "gestion/editar_oferta.html", {"form": form, "oferta": oferta})


@solo("moderador")
def empleadores(request):
    lista = Empresa.objects.select_related("usuario", "distrito").order_by("verificada", "nombre")
    return render(request, "gestion/empleadores.html", {"empresas": lista})
