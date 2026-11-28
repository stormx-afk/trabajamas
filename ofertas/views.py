from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from cuentas.permisos import solo
from gestion.models import registrar
from .catalogos import RUBROS
from .forms import FiltroForm, OfertaForm, PostulacionForm, ReporteForm
from .models import Oferta, Postulacion


def inicio(request):
    vigentes = Oferta.objects.vigentes()
    por_rubro = dict(vigentes.values_list("rubro").annotate(n=Count("id")))
    rubros = [(clave, nombre, por_rubro.get(clave, 0)) for clave, nombre in RUBROS if por_rubro.get(clave)]
    return render(request, "inicio.html", {
        "ultimas": vigentes.select_related("empresa")[:6],
        "total_vigentes": vigentes.count(),
        "total_empresas": vigentes.exclude(empresa=None).values("empresa").distinct().count(),
        "rubros": rubros,
        "filtro": FiltroForm(),
    })


def lista(request):
    """Buscador con filtros por zona, rubro y tipo de contrato (RF3)."""
    form = FiltroForm(request.GET or None)
    ofertas = Oferta.objects.vigentes().select_related("empresa")
    if form.is_valid():
        d = form.cleaned_data
        if d["q"]:
            ofertas = ofertas.filter(Q(titulo__icontains=d["q"]) | Q(descripcion__icontains=d["q"])
                                     | Q(requisitos__icontains=d["q"]) | Q(empresa__nombre__icontains=d["q"])
                                     | Q(nombre_empleador__icontains=d["q"]))
        for campo, filtro in [("rubro", "rubro"), ("zona", "zona"), ("tipo", "tipo_contrato"), ("jornada", "jornada")]:
            if d[campo]:
                ofertas = ofertas.filter(**{filtro: d[campo]})
    pagina = Paginator(ofertas, 12).get_page(request.GET.get("pagina"))
    params = request.GET.copy()
    params.pop("pagina", None)
    return render(request, "ofertas/lista.html", {"form": form, "pagina": pagina, "params": params.urlencode()})


def detalle(request, pk):
    oferta = get_object_or_404(Oferta.objects.select_related("empresa"), pk=pk)
    u = request.user
    es_duenio = u.is_authenticated and u.es_empleador and oferta.empresa and oferta.empresa.usuario_id == u.id
    if not oferta.vigente and not es_duenio and not (u.is_authenticated and u.es_moderador):
        messages.info(request, "Esa oferta ya no está disponible.")
        return redirect("ofertas:lista")
    ya_postulo = u.is_authenticated and u.es_joven and oferta.postulaciones.filter(joven=u).exists()
    return render(request, "ofertas/detalle.html", {
        "oferta": oferta, "ya_postulo": ya_postulo, "es_duenio": es_duenio,
        "form_postular": PostulacionForm(), "form_reporte": ReporteForm(),
    })


@require_POST
@solo("joven")
def postular(request, pk):
    """Postulación con un clic (RF4)."""
    oferta = get_object_or_404(Oferta.objects.vigentes(), pk=pk)
    if oferta.postulaciones.filter(joven=request.user).exists():
        messages.info(request, "Ya postulaste a esta oferta.")
        return redirect(oferta)
    perfil = getattr(request.user, "perfil", None)
    if not perfil or not perfil.completo:
        messages.warning(request, "Antes de postular completa tu perfil: formación, habilidades y zona.")
        return redirect("cuentas:perfil")
    form = PostulacionForm(request.POST)
    if form.is_valid():
        post = form.save(commit=False)
        post.oferta, post.joven = oferta, request.user
        post.save()
        post.historial.create(estado=post.estado, cambiado_por=request.user, nota="Postulación enviada")
        registrar(request.user, "Postuló", oferta)
        messages.success(request, "¡Postulación enviada! Puedes ver su estado en «Mis postulaciones».")
    return redirect(oferta)


@solo("joven")
def mis_postulaciones(request):
    posts = request.user.postulaciones.select_related("oferta", "oferta__empresa").prefetch_related("historial")
    return render(request, "ofertas/mis_postulaciones.html", {"postulaciones": posts})


@require_POST
def reportar(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk)
    form = ReporteForm(request.POST)
    if form.is_valid():
        rep = form.save(commit=False)
        rep.oferta = oferta
        rep.usuario = request.user if request.user.is_authenticated else None
        rep.save()
        registrar(request.user, "Reportó oferta", oferta, rep.get_motivo_display())
        messages.success(request, "Gracias. Un moderador revisará esta oferta.")
    return redirect("ofertas:lista")


# ---------- Empleador (RF5 y RF6) ----------

@solo("empleador")
def panel_empleador(request):
    ofertas = request.user.empresa.ofertas.annotate(
        n_post=Count("postulaciones"),
        n_nuevas=Count("postulaciones", filter=Q(postulaciones__estado="enviada")),
    )
    return render(request, "ofertas/panel_empleador.html", {"ofertas": ofertas, "empresa": request.user.empresa})


@solo("empleador")
def publicar(request, pk=None):
    oferta = get_object_or_404(Oferta, pk=pk, empresa=request.user.empresa) if pk else None
    form = OfertaForm(request.POST or None, instance=oferta)
    if request.method == "POST" and form.is_valid():
        o = form.save(commit=False)
        o.empresa = request.user.empresa
        o.creado_por = request.user
        o.fuente = "plataforma"
        o.estado = Oferta.Estado.REVISION  # toda edición vuelve a revisión
        o.save()
        registrar(request.user, "Editó oferta" if pk else "Publicó oferta", o)
        messages.success(request, "Oferta enviada. Quedará visible cuando un moderador la apruebe.")
        return redirect("ofertas:panel_empleador")
    return render(request, "ofertas/publicar.html", {"form": form, "oferta": oferta})


@require_POST
@solo("empleador")
def cerrar(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk, empresa=request.user.empresa)
    oferta.estado = Oferta.Estado.CERRADA
    oferta.save(update_fields=["estado", "actualizada"])
    registrar(request.user, "Cerró oferta", oferta)
    messages.success(request, "Oferta cerrada.")
    return redirect("ofertas:panel_empleador")


@solo("empleador")
def postulantes(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk, empresa=request.user.empresa)
    posts = oferta.postulaciones.select_related("joven", "joven__perfil")
    # Al abrir la lista, las postulaciones nuevas pasan a "vista"
    for p in posts:
        if p.estado == Postulacion.Estado.ENVIADA:
            p.cambiar_estado(Postulacion.Estado.VISTA, request.user, "El empleador abrió la lista")
    return render(request, "ofertas/postulantes.html", {
        "oferta": oferta, "postulaciones": posts,
        "estados": [e for e in Postulacion.Estado.choices if e[0] not in ("enviada", "vista")],
    })


@require_POST
@solo("empleador")
def cambiar_estado(request, pk):
    post = get_object_or_404(Postulacion, pk=pk, oferta__empresa=request.user.empresa)
    nuevo = request.POST.get("estado")
    if nuevo in Postulacion.Estado.values:
        post.cambiar_estado(nuevo, request.user, request.POST.get("nota", "")[:200])
        registrar(request.user, "Cambió estado de postulación", post, post.get_estado_display())
        messages.success(request, f"Estado actualizado: {post.get_estado_display()}.")
    return redirect("ofertas:postulantes", pk=post.oferta_id)
