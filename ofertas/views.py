from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST

from cuentas.permisos import solo
from gestion.models import notificar, registrar
from .catalogos import RUBROS
from .forms import FiltroForm, OfertaForm, PostulacionForm, ReporteForm
from .models import Distrito, Oferta, Postulacion, Provincia


ICONOS_RUBRO = {
    "construccion": "🏗️", "salud": "🩺", "educacion": "📚", "administracion": "📊", "derecho": "⚖️",
    "ingenieria": "📐", "comercio": "🛍️", "gastronomia": "🍽️", "transporte": "🚚", "agricultura": "🌾",
    "tecnologia": "💻", "servicios": "🧰", "seguridad": "🛡️", "otros": "✨",
}


def portada(request):
    """Pantalla inicial: presentación, los dos tipos de acceso y un resumen de las ofertas."""
    from cuentas.models import Empresa
    vigentes = Oferta.objects.vigentes()
    por_rubro = dict(vigentes.values_list("rubro").annotate(n=Count("id")))
    return render(request, "portada.html", {
        "total_vigentes": vigentes.count(),
        "total_regiones": vigentes.exclude(distrito=None).values("distrito__provincia__departamento").distinct().count(),
        "total_empleadores": Empresa.objects.filter(verificada=True).count(),
        "rubros": [(c, n, ICONOS_RUBRO.get(c, "✨"), por_rubro.get(c, 0)) for c, n in RUBROS],
        "recientes": vigentes.select_related("empresa", "distrito__provincia__departamento")
                             .prefetch_related("tipos_empleo")[:3],
    })


def terminos(request):
    return render(request, "terminos.html")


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
    """Panel de trabajos con filtros combinables (RF3): ubicación (región > provincia > distrito),
    rubro, tipo de empleo, jornada, modalidad y texto. Si la petición viene del JavaScript
    de la página, solo devuelve el bloque de resultados para actualizarlo sin recargar."""
    form = FiltroForm(request.GET or None)
    ofertas = (Oferta.objects.vigentes()
               .select_related("empresa", "distrito__provincia__departamento")
               .prefetch_related("tipos_empleo"))
    hay_filtros = False
    if form.is_valid():
        d = form.cleaned_data
        hay_filtros = any(v for k, v in d.items() if k != "orden")
        if d["orden"] == "vence":
            ofertas = ofertas.order_by("fecha_vencimiento", "-creada")
        elif d["orden"] == "vacantes":
            ofertas = ofertas.order_by("-vacantes", "-creada")
        if d["q"]:
            ofertas = ofertas.filter(Q(titulo__icontains=d["q"]) | Q(descripcion__icontains=d["q"])
                                     | Q(requisitos__icontains=d["q"]) | Q(empresa__nombre__icontains=d["q"])
                                     | Q(nombre_empleador__icontains=d["q"]))
        if d["distrito"]:
            ofertas = ofertas.filter(distrito_id=d["distrito"])
        elif d["provincia"]:
            ofertas = ofertas.filter(distrito__provincia_id=d["provincia"])
        elif d["departamento"]:
            ofertas = ofertas.filter(distrito__provincia__departamento_id=d["departamento"])
        if d["rubro"]:
            ofertas = ofertas.filter(rubro=d["rubro"])
        if d["tipo_empleo"]:
            ofertas = ofertas.filter(tipos_empleo__codigo=d["tipo_empleo"])
        if d["jornada"]:
            ofertas = ofertas.filter(jornada=d["jornada"])
        if d["tipo"]:
            ofertas = ofertas.filter(tipo_contrato=d["tipo"])
    ofertas = ofertas.distinct()
    pagina = Paginator(ofertas, 12).get_page(request.GET.get("pagina"))
    params = request.GET.copy()
    params.pop("pagina", None)
    contexto = {"form": form, "pagina": pagina, "params": params.urlencode(), "hay_filtros": hay_filtros}
    if request.headers.get("X-Requested-With") == "fetch":
        return render(request, "ofertas/_resultados.html", contexto)
    return render(request, "ofertas/lista.html", contexto)


@cache_control(max_age=86400, public=True)
def ubigeo(request, nivel):
    """Lista de provincias de una región o de distritos de una provincia (para las listas encadenadas)."""
    padre = request.GET.get("padre", "")
    if nivel == "provincias" and len(padre) == 2 and padre.isdigit():
        datos = Provincia.objects.filter(departamento_id=padre)
    elif nivel == "distritos" and len(padre) == 4 and padre.isdigit():
        datos = Distrito.objects.filter(provincia_id=padre)
    else:
        datos = []
    return JsonResponse({"opciones": [[x.pk, str(x)] for x in datos]})


def detalle(request, pk):
    oferta = get_object_or_404(Oferta.objects.select_related("empresa"), pk=pk)
    u = request.user
    es_duenio = u.is_authenticated and u.es_empleador and oferta.empresa and oferta.empresa.usuario_id == u.id
    if not oferta.vigente and not es_duenio and not (u.is_authenticated and u.es_moderador):
        messages.info(request, "Esa oferta ya no está disponible.")
        return redirect("ofertas:lista")
    ya_postulo = u.is_authenticated and u.es_joven and oferta.postulaciones.filter(joven=u).exclude(estado="retirada").exists()
    return render(request, "ofertas/detalle.html", {
        "oferta": oferta, "ya_postulo": ya_postulo, "es_duenio": es_duenio,
        "form_postular": PostulacionForm(), "form_reporte": ReporteForm(),
    })


@require_POST
@solo("joven")
def postular(request, pk):
    """Postulación con un clic (RF4)."""
    oferta = get_object_or_404(Oferta.objects.vigentes(), pk=pk)
    previa = oferta.postulaciones.filter(joven=request.user).first()
    if previa and previa.estado != Postulacion.Estado.RETIRADA:
        messages.info(request, "Ya postulaste a esta oferta.")
        return redirect(oferta)
    perfil = getattr(request.user, "perfil", None)
    if not perfil or not perfil.completo:
        messages.warning(request, "Antes de postular completa tu perfil: formación, habilidades y el distrito donde vives.")
        return redirect("cuentas:perfil")
    form = PostulacionForm(request.POST)
    if form.is_valid():
        if previa:  # había retirado su postulación y vuelve a postular
            post = previa
            post.mensaje = form.cleaned_data["mensaje"]
            post.save(update_fields=["mensaje"])
            post.cambiar_estado(Postulacion.Estado.ENVIADA, request.user, "Volvió a postular")
        else:
            post = form.save(commit=False)
            post.oferta, post.joven = oferta, request.user
            post.save()
            post.historial.create(estado=post.estado, cambiado_por=request.user, nota="Postulación enviada")
        registrar(request.user, "Postuló", oferta)
        if oferta.empresa:
            notificar(oferta.empresa.usuario, f"Nuevo postulante para «{oferta.titulo}»: {request.user.get_full_name()}.",
                      reverse("ofertas:postulantes", args=[oferta.pk]), asunto="Tienes un nuevo postulante")
        messages.success(request, "¡Postulación enviada! Te avisaremos cuando el empleador la revise.")
    return redirect(oferta)


@require_POST
@solo("joven")
def retirar(request, pk):
    """El postulante retira su postulación (puede volver a postular mientras la oferta esté vigente)."""
    post = get_object_or_404(Postulacion, pk=pk, joven=request.user)
    if not post.se_puede_retirar:
        messages.info(request, "Esta postulación ya terminó; no se puede retirar.")
        return redirect("ofertas:mis_postulaciones")
    post.cambiar_estado(Postulacion.Estado.RETIRADA, request.user, "El postulante retiró su postulación")
    registrar(request.user, "Retiró su postulación", post.oferta)
    if post.oferta.empresa:
        notificar(post.oferta.empresa.usuario,
                  f"{request.user.get_full_name()} retiró su postulación a «{post.oferta.titulo}».",
                  reverse("ofertas:postulantes", args=[post.oferta_id]))
    messages.success(request, f"Retiraste tu postulación a «{post.oferta.titulo}».")
    return redirect("ofertas:mis_postulaciones")


@solo("joven")
def mis_postulaciones(request):
    from gestion.views import ya_respondio
    posts = request.user.postulaciones.select_related("oferta", "oferta__empresa").prefetch_related("historial")
    return render(request, "ofertas/mis_postulaciones.html", {
        "postulaciones": posts, "mostrar_encuesta": posts.exists() and not ya_respondio(request.user)})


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
    from gestion.views import ya_respondio
    return render(request, "ofertas/panel_empleador.html", {
        "ofertas": ofertas, "empresa": request.user.empresa,
        "mostrar_encuesta": ofertas.exists() and not ya_respondio(request.user)})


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
        form.save_m2m()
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
            notificar(p.joven, f"{oferta.empleador} vio tu postulación a «{oferta.titulo}».",
                      reverse("ofertas:mis_postulaciones"))
    return render(request, "ofertas/postulantes.html", {
        "oferta": oferta, "postulaciones": posts,
        "estados": [e for e in Postulacion.Estado.choices if e[0] not in ("enviada", "vista", "retirada")],
    })


@require_POST
@solo("empleador")
def cambiar_estado(request, pk):
    post = get_object_or_404(Postulacion, pk=pk, oferta__empresa=request.user.empresa)
    nuevo = request.POST.get("estado")
    if post.estado == Postulacion.Estado.RETIRADA:
        messages.info(request, "El postulante retiró esta postulación.")
    elif nuevo in Postulacion.Estado.values and nuevo not in ("enviada", "retirada") and nuevo != post.estado:
        post.cambiar_estado(nuevo, request.user, request.POST.get("nota", "")[:200])
        registrar(request.user, "Cambió estado de postulación", post, post.get_estado_display())
        textos = {
            "entrevista": f"¡Buenas noticias! {post.oferta.empleador} te citó a entrevista para «{post.oferta.titulo}». Revisa tu WhatsApp o correo.",
            "seleccionada": f"¡Felicitaciones! Fuiste seleccionado(a) para «{post.oferta.titulo}».",
            "no_seleccionada": f"Tu postulación a «{post.oferta.titulo}» no fue seleccionada esta vez. ¡Sigue postulando!",
        }
        notificar(post.joven, textos.get(nuevo, f"Tu postulación a «{post.oferta.titulo}» cambió a: {post.get_estado_display()}."),
                  reverse("ofertas:mis_postulaciones"), asunto="Tu postulación cambió de estado")
        messages.success(request, f"Estado actualizado: {post.get_estado_display()}. Le avisamos al postulante.")
    return redirect("ofertas:postulantes", pk=post.oferta_id)
