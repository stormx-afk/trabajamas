from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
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
    """Pantalla de bienvenida: solo la presentación y los dos accesos."""
    return render(request, "portada.html")


def requiere_ingreso(vista):
    """Las ofertas solo se ven después de ingresar (postulante, empleador o moderador)."""
    from functools import wraps
    from urllib.parse import urlencode

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.info(request, "Ingresa con tu DNI para ver las ofertas de trabajo.")
            return redirect(f"{reverse('cuentas:ingreso_dni')}?{urlencode({'next': request.get_full_path()})}")
        return vista(request, *args, **kwargs)
    return envoltura


def terminos(request):
    return render(request, "terminos.html")


def inicio(request):
    """Página anterior de inicio: ahora lleva a cada usuario a su lugar."""
    u = request.user
    if not u.is_authenticated:
        return redirect("portada")
    if u.es_empleador:
        return redirect("ofertas:panel_empleador")
    if u.es_moderador:
        return redirect("gestion:panel")
    return inicio_postulante(request)


def inicio_postulante(request):
    """Página principal del postulante: bienvenida, buscador, últimas, recomendadas, ciudades y categorías."""
    from .catalogos import CIUDADES
    u = request.user
    perfil = getattr(u, "perfil", None)
    vigentes = Oferta.objects.vigentes().select_related("empresa", "distrito__provincia__departamento") \
        .prefetch_related("tipos_empleo")
    ya = set(u.postulaciones.exclude(estado="retirada").values_list("oferta_id", flat=True))
    ultimas = list(vigentes.order_by("-creada")[:6])
    # Recomendadas: misma provincia que el postulante y categorías a las que ya postuló; si no hay datos, las que vencen pronto.
    rubros = set(u.postulaciones.values_list("oferta__rubro", flat=True))
    criterio = Q()
    if perfil and perfil.distrito_id:
        criterio |= Q(distrito__provincia_id=perfil.distrito.provincia_id)
    if rubros:
        criterio |= Q(rubro__in=rubros)
    base = vigentes.exclude(pk__in=ya).exclude(pk__in=[o.pk for o in ultimas[:3]])
    recomendadas = list(base.filter(criterio).order_by("fecha_vencimiento")[:3]) if criterio else []
    motivo = "Según tu ubicación y las categorías a las que postulaste" if recomendadas else "Vencen pronto: postula a tiempo"
    if len(recomendadas) < 3:
        recomendadas += list(base.exclude(pk__in=[o.pk for o in recomendadas]).order_by("fecha_vencimiento")[:3 - len(recomendadas)])
    conteo = dict(vigentes.values_list("distrito__provincia_id").annotate(n=Count("id")).values_list("distrito__provincia_id", "n"))
    ciudades = [(cod, nombre, conteo.get(cod, 0)) for cod, nombre in CIUDADES]
    nombres_rubro = dict(RUBROS)
    categorias = [(r, nombres_rubro.get(r, r), n, ICONOS_RUBRO.get(r, "✨")) for r, n in
                  vigentes.values_list("rubro").annotate(n=Count("id")).order_by("-n").values_list("rubro", "n")]
    posts = u.postulaciones.exclude(estado="retirada")
    resumen = {"activas": posts.exclude(estado__in=["no_seleccionada", "seleccionada"]).count(),
               "entrevistas": posts.filter(estado="entrevista").count(),
               "aceptadas": posts.filter(estado="seleccionada").count()}
    return render(request, "ofertas/inicio_postulante.html", {
        "ultimas": ultimas, "recomendadas": recomendadas, "motivo_recomendadas": motivo, "ciudades": ciudades,
        "categorias": categorias, "resumen": resumen, "filtro": FiltroForm(), "total": vigentes.count(),
        "proxima_entrevista": posts.filter(estado="entrevista", entrevista_fecha__gte=timezone.localdate())
                                   .select_related("oferta").order_by("entrevista_fecha").first()})


@requiere_ingreso
def lista(request):
    if request.user.es_empleador:
        return redirect("ofertas:panel_empleador")
    return _lista(request)


def _lista(request):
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
        if d["orden"] == "recientes":
            ofertas = ofertas.order_by("-creada")
        if d["orden"] == "vence":
            ofertas = ofertas.order_by("fecha_vencimiento", "-creada")
        elif d["orden"] == "vacantes":
            ofertas = ofertas.order_by("-vacantes", "-creada")
        if d["q"]:
            ofertas = ofertas.filter(Q(titulo__icontains=d["q"]) | Q(descripcion__icontains=d["q"])
                                     | Q(requisitos__icontains=d["q"]) | Q(empresa__nombre__icontains=d["q"])
                                     | Q(nombre_empleador__icontains=d["q"]))
        if d.get("ciudad"):
            ofertas = ofertas.filter(distrito__provincia_id=d["ciudad"])
        if d.get("salario"):
            minimo, _, maximo = d["salario"].partition("-")
            ofertas = ofertas.filter(sueldo_monto__gte=int(minimo or 0))
            if maximo:
                ofertas = ofertas.filter(sueldo_monto__lt=int(maximo)) if minimo != "0" else ofertas.filter(sueldo_monto__lte=int(maximo))
        if d.get("nivel_estudios"):
            ofertas = ofertas.filter(nivel_estudios=d["nivel_estudios"])
        if d.get("confirmacion") == "confirmado":
            ofertas = ofertas.filter(Q(empresa__isnull=True) | Q(empresa__verificada=True))
        elif d.get("confirmacion") == "por_confirmar":
            ofertas = ofertas.filter(empresa__verificada=False)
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
    # Cercanía: si el postulante indicó su distrito, primero las ofertas de su distrito, luego su provincia y su región
    mi_distrito = None
    perfil = getattr(request.user, "perfil", None) if request.user.is_authenticated else None
    if perfil and perfil.distrito_id:
        mi_distrito = perfil.distrito
        ofertas = ofertas.annotate(cercania=Case(
            When(distrito_id=mi_distrito.pk, then=Value(0)),
            When(distrito__provincia_id=mi_distrito.provincia_id, then=Value(1)),
            When(distrito__provincia__departamento_id=mi_distrito.provincia.departamento_id, then=Value(2)),
            default=Value(3), output_field=IntegerField()))
        orden = form.cleaned_data.get("orden") if form.is_valid() else ""
        if not orden:
            ofertas = ofertas.order_by("cercania", "-creada")
    elif form.is_valid() and form.cleaned_data.get("orden") == "recientes":
        ofertas = ofertas.order_by("-creada")
    ofertas = ofertas.distinct()
    pagina = Paginator(ofertas, 12).get_page(request.GET.get("pagina"))
    params = request.GET.copy()
    params.pop("pagina", None)
    contexto = {"form": form, "pagina": pagina, "params": params.urlencode(), "hay_filtros": hay_filtros,
                "mi_distrito": mi_distrito, "es_postulante": request.user.es_joven}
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


def _contexto_detalle(request, oferta, form_postular=None):
    u = request.user
    es_duenio = u.is_authenticated and u.es_empleador and oferta.empresa and oferta.empresa.usuario_id == u.id
    previa = oferta.postulaciones.filter(joven=u).first() if u.is_authenticated and u.es_joven else None
    if form_postular is None and u.is_authenticated and u.es_joven:
        form_postular = PostulacionForm(oferta=oferta, usuario=u)
    valoracion = None
    if oferta.empresa_id:
        from django.db.models import Avg
        valoracion = oferta.empresa.opiniones.filter(estado="aprobada").aggregate(promedio=Avg("calificacion"), total=Count("id"))
        valoracion = valoracion if valoracion["total"] else None
    return {"oferta": oferta, "ya_postulo": bool(previa and previa.estado != "retirada"), "es_duenio": es_duenio,
            "form_postular": form_postular, "form_reporte": ReporteForm(), "valoracion": valoracion}


@requiere_ingreso
def detalle(request, pk):
    oferta = get_object_or_404(Oferta.objects.select_related("empresa"), pk=pk)
    u = request.user
    es_duenio = u.is_authenticated and u.es_empleador and oferta.empresa and oferta.empresa.usuario_id == u.id
    if u.es_empleador and not es_duenio:
        # El panel del empleador solo muestra sus propias publicaciones.
        messages.info(request, "Como empleador solo puedes ver tus propias publicaciones.")
        return redirect("ofertas:panel_empleador")
    if not oferta.vigente and not es_duenio and not u.es_moderador:
        messages.info(request, "Esa oferta ya no está disponible.")
        return redirect("ofertas:lista")
    if u.es_joven:
        from .models import VistaOferta
        VistaOferta.objects.get_or_create(oferta=oferta, usuario=u)
    return render(request, "ofertas/detalle.html", _contexto_detalle(request, oferta))


@require_POST
@solo("joven")
def postular(request, pk):
    """Postulación (RF4). Pide solo lo necesario según el tipo de puesto."""
    from cuentas.documentos import guardar_documento
    oferta = get_object_or_404(Oferta.objects.vigentes(), pk=pk)
    if not oferta.confirmada:
        messages.warning(request, "Esta oferta está POR CONFIRMAR: podrás postular cuando se valide al empleador.")
        return redirect(oferta)
    previa = oferta.postulaciones.filter(joven=request.user).first()
    if previa and previa.estado != Postulacion.Estado.RETIRADA:
        messages.info(request, "Ya postulaste a esta oferta.")
        return redirect(oferta)
    form = PostulacionForm(request.POST, request.FILES, oferta=oferta, usuario=request.user)
    if not form.is_valid():
        messages.error(request, "Revisa los datos de tu postulación.")
        return render(request, "ofertas/detalle.html", _contexto_detalle(request, oferta, form), status=400)
    d = form.cleaned_data
    u = request.user
    u.email, u.whatsapp = d["correo"].lower(), d["celular"]
    u.save(update_fields=["email", "whatsapp"])
    perfil = getattr(u, "perfil", None)
    if perfil:
        if d.get("disponibilidad"):
            perfil.disponibilidad = d["disponibilidad"]
        if d.get("experiencia") and not perfil.experiencia.strip():
            perfil.experiencia = d["experiencia"]
        if d.get("formacion"):
            perfil.formacion = d["formacion"]
        perfil.save()
    docs = {}
    for tipo in ("cv", "titulo", "certificados"):
        if d.get(tipo):
            docs[tipo] = guardar_documento(u, tipo, d[tipo])
        elif tipo in form.documentos_guardados:
            docs[tipo] = form.documentos_guardados[tipo]
    datos = dict(mensaje=d.get("mensaje", ""), celular=d["celular"], correo=d["correo"].lower(),
                 disponibilidad=d.get("disponibilidad") or getattr(perfil, "disponibilidad", ""),
                 experiencia=d.get("experiencia", ""), cv=docs.get("cv"), titulo=docs.get("titulo"),
                 certificados=docs.get("certificados"))
    if previa:  # había retirado su postulación y vuelve a postular
        for k, v in datos.items():
            setattr(previa, k, v)
        previa.save()
        post = previa
        post.cambiar_estado(Postulacion.Estado.ENVIADA, u, "Volvió a postular")
    else:
        post = Postulacion.objects.create(oferta=oferta, joven=u, **datos)
        post.historial.create(estado=post.estado, cambiado_por=u, nota="Postulación enviada")
    registrar(u, "Postuló", oferta, f"Documentos: {', '.join(docs) or 'ninguno'}")
    if oferta.empresa:
        notificar(oferta.empresa.usuario, f"Nuevo postulante para «{oferta.titulo}»: {u.nombre_protegido}.",
                  reverse("ofertas:postulantes", args=[oferta.pk]), asunto="Tienes un nuevo postulante")
    messages.success(request, "¡Postulación enviada! Te escribiremos a tu correo cuando el empleador responda.")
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
                  f"{request.user.nombre_protegido} retiró su postulación a «{post.oferta.titulo}».",
                  reverse("ofertas:postulantes", args=[post.oferta_id]))
    messages.success(request, f"Retiraste tu postulación a «{post.oferta.titulo}».")
    return redirect("ofertas:mis_postulaciones")


@solo("joven")
def mis_postulaciones(request):
    from gestion.views import ya_respondio
    posts = request.user.postulaciones.select_related("oferta", "oferta__empresa").prefetch_related("historial")
    cuenta = dict(posts.values_list("estado").annotate(n=Count("id")).values_list("estado", "n"))
    conteo = [(k, n, cuenta[k]) for k, n in Postulacion.Estado.choices if cuenta.get(k)]
    return render(request, "ofertas/mis_postulaciones.html", {
        "postulaciones": posts, "conteo": conteo, "mostrar_encuesta": posts.exists() and not ya_respondio(request.user)})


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
    """Panel del empleador: solo sus propias publicaciones, con resumen y gráficos."""
    empresa = request.user.empresa
    ofertas = list(empresa.ofertas.annotate(
        n_post=Count("postulaciones", filter=~Q(postulaciones__estado="retirada"), distinct=True),
        n_nuevas=Count("postulaciones", filter=Q(postulaciones__estado="enviada"), distinct=True),
        n_interesados=Count("vistas", distinct=True),
    ).order_by("-creada"))
    posts = Postulacion.objects.filter(oferta__empresa=empresa).exclude(estado="retirada")
    hoy = timezone.localdate()
    resumen = {
        "publicadas": len(ofertas),
        "activas": sum(1 for o in ofertas if o.estado == Oferta.Estado.PUBLICADA and o.fecha_vencimiento >= hoy),
        "postulantes": posts.values("joven").distinct().count(),
        "interesados": empresa.ofertas.aggregate(n=Count("vistas__usuario", distinct=True))["n"],
        "pendientes": posts.filter(estado="enviada").count(),
    }
    # Gráfico 1: interesados y postulantes por oferta (las 6 más recientes)
    grafico_ofertas = [o for o in ofertas if o.estado != Oferta.Estado.RECHAZADA][:6]
    tope = max([max(o.n_interesados, o.n_post) for o in grafico_ofertas] + [1])
    barras = [{"titulo": o.titulo, "interesados": o.n_interesados, "postulantes": o.n_post,
               "pi": round(o.n_interesados * 100 / tope), "pp": round(o.n_post * 100 / tope)} for o in grafico_ofertas]
    # Gráfico 2: postulaciones por estado
    cuenta = dict(posts.values_list("estado").annotate(n=Count("id")).values_list("estado", "n"))
    total = sum(cuenta.values()) or 1
    colores = {"enviada": "#c79a2b", "vista": "#5b7fb8", "entrevista": "#17305c", "seleccionada": "#1f7a4d",
               "no_seleccionada": "#9aa1ad"}
    por_estado, acumulado = [], 0
    for clave, nombre in Postulacion.Estado.choices:
        n = cuenta.get(clave, 0)
        if clave == "retirada" or not n:
            continue
        pct = n * 100 / total
        por_estado.append({"clave": clave, "nombre": nombre, "n": n, "pct": round(pct),
                           "color": colores.get(clave, "#888"),
                           "dash": f"{pct:.2f} {100 - pct:.2f}", "offset": f"{25 - acumulado:.2f}"})
        acumulado += n * 100 / total
    from gestion.views import ya_respondio
    return render(request, "ofertas/panel_empleador.html", {
        "ofertas": ofertas, "empresa": empresa, "resumen": resumen, "barras": barras, "por_estado": por_estado,
        "total_postulaciones": sum(cuenta.values()),
        "ultimas_postulaciones": posts.select_related("oferta", "joven__perfil").order_by("-creada")[:5],
        "mostrar_encuesta": bool(ofertas) and not ya_respondio(request.user)})


@require_POST
@solo("empleador")
def eliminar(request, pk):
    """Elimina una publicación propia. Si tenía postulantes, se les avisa antes de borrarla."""
    oferta = get_object_or_404(Oferta, pk=pk, empresa=request.user.empresa)
    activos = oferta.postulaciones.exclude(estado__in=["retirada", "no_seleccionada"]).select_related("joven")
    for p in activos:
        notificar(p.joven, f"La oferta «{oferta.titulo}» de {oferta.empleador} fue retirada por el empleador.",
                  reverse("ofertas:lista"), asunto="Una oferta a la que postulaste fue retirada")
    titulo = oferta.titulo
    registrar(request.user, "Eliminó oferta", f"Oferta «{titulo}»", f"{oferta.postulaciones.count()} postulaciones")
    oferta.delete()
    messages.success(request, f"Se eliminó la publicación «{titulo}».")
    return redirect("ofertas:panel_empleador")


def aplicar_moderacion(oferta):
    """Pasa la oferta por el moderador con IA y actúa según su decisión."""
    from cuentas.models import Usuario
    from django.db.models import Q as _Q
    from django.utils import timezone as tz
    from .moderacion_ia import moderar
    r = moderar(oferta)
    oferta.ia_decision, oferta.ia_motivos, oferta.ia_riesgo = r.decision, "\n".join(r.motivos), r.riesgo
    oferta.ia_revisada_en = tz.now()
    if r.decision == "aprobar":
        oferta.estado, oferta.motivo_rechazo, oferta.fecha_revision, oferta.revisado_por = \
            Oferta.Estado.PUBLICADA, "", tz.now(), None
    elif r.decision == "rechazar":
        oferta.estado = Oferta.Estado.RECHAZADA
        oferta.motivo_rechazo = ("; ".join(r.motivos) or "No cumple las reglas de publicación.")[:300]
        oferta.fecha_revision, oferta.revisado_por = tz.now(), None
    else:
        oferta.estado = Oferta.Estado.REVISION
    oferta.save()
    registrar(None, f"Moderación automática: {r.decision}", oferta, f"Riesgo {r.riesgo}. " + "; ".join(r.motivos))
    if r.decision == "revisar":
        for mod in Usuario.objects.filter(_Q(rol="moderador") | _Q(is_staff=True), is_active=True):
            notificar(mod, f"Oferta pendiente de revisión: «{oferta.titulo}» ({oferta.empleador}).",
                      reverse("gestion:panel"))
    elif r.decision == "rechazar" and oferta.empresa:
        notificar(oferta.empresa.usuario, f"Tu oferta «{oferta.titulo}» fue rechazada: {oferta.motivo_rechazo}",
                  reverse("ofertas:panel_empleador"), asunto="Tu oferta necesita cambios")
    return r


@solo("empleador")
def publicar(request, pk=None):
    oferta = get_object_or_404(Oferta, pk=pk, empresa=request.user.empresa) if pk else None
    form = OfertaForm(request.POST or None, instance=oferta)
    if request.method == "POST" and form.is_valid():
        o = form.save(commit=False)
        o.empresa = request.user.empresa
        if not pk:
            o.creado_por = request.user
        o.fuente = "plataforma"
        o.estado = Oferta.Estado.REVISION  # toda edición vuelve a revisión
        o.save()
        form.save_m2m()
        registrar(request.user, "Editó oferta" if pk else "Publicó oferta", o)
        aplicar_moderacion(o)
        empresa = o.empresa
        from django.conf import settings as conf
        if (o.estado == Oferta.Estado.PUBLICADA and conf.MODO_DEMO and not empresa.verificada
                and empresa.validada_en):
            # Validación automática de DEMOSTRACIÓN: su RUC/DNI ya se validó con SUNAT/RENIEC al registrarse.
            empresa.verificar(automatica=True)
            registrar(None, "Validación automática de demostración", empresa, "Empleador con RUC/DNI validado")
        if o.estado == Oferta.Estado.PUBLICADA and o.confirmada:
            messages.success(request, "¡Oferta CONFIRMADA! Ya la ven los postulantes y pueden postular."
                             + (" (Validación automática de demostración.)" if empresa.verificacion_automatica else ""))
        elif o.estado == Oferta.Estado.PUBLICADA:
            messages.info(request, "Tu oferta pasó la revisión de contenido y ya la ven los postulantes como "
                                   "POR CONFIRMAR. Podrán postular cuando un moderador valide tu negocio.")
        elif o.estado == Oferta.Estado.RECHAZADA:
            messages.error(request, "La revisión automática rechazó la oferta. Revisa el motivo, corrígela y envíala de nuevo.")
        else:
            messages.info(request, "Tu oferta quedó pendiente: un moderador la revisará pronto.")
        return redirect("ofertas:panel_empleador")
    from django.conf import settings as conf
    from .moderacion_ia import ia_activa
    return render(request, "ofertas/publicar.html", {"form": form, "oferta": oferta, "modo_demo": conf.MODO_DEMO,
                                                     "ia_activa": ia_activa()})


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
    posts = oferta.postulaciones.select_related("joven", "joven__perfil", "cv", "titulo", "certificados")
    # Al abrir la lista, las postulaciones nuevas pasan a "vista"
    for p in posts:
        if p.estado == Postulacion.Estado.ENVIADA:
            p.cambiar_estado(Postulacion.Estado.VISTA, request.user, "El empleador abrió la lista")
            notificar(p.joven, f"{oferta.empleador} vio tu postulación a «{oferta.titulo}».",
                      reverse("ofertas:mis_postulaciones"))
    from cuentas.models import PerfilJoven
    return render(request, "ofertas/postulantes.html", {
        "oferta": oferta, "postulaciones": posts, "disponibilidades": PerfilJoven.Disponibilidad.choices,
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


def _correo_respuesta(post):
    """Arma el asunto, el aviso corto y el cuerpo del correo para el postulante."""
    o = post.oferta
    hola = f"Hola, {(post.joven.first_name.split() or [''])[0].title()}:"
    contacto = []
    if o.empresa and o.empresa.usuario.email:
        contacto.append(f"Correo: {o.empresa.usuario.email}")
    whatsapp = o.contacto_whatsapp or (o.empresa.usuario.whatsapp if o.empresa else "")
    if whatsapp:
        contacto.append(f"WhatsApp: {whatsapp}")
    datos_contacto = ("\n\nContacto del empleador:\n" + "\n".join(contacto)) if contacto else ""
    mensaje = f"\n\nMensaje del empleador:\n{post.respuesta_mensaje}" if post.respuesta_mensaje else ""
    if post.estado == Postulacion.Estado.ENTREVISTA:
        modalidad = post.get_entrevista_modalidad_display()
        asunto = f"Entrevista para {o.titulo} – {o.empleador}"
        aviso = f"{o.empleador} te citó a entrevista para «{o.titulo}» el {post.entrevista_fecha:%d/%m/%Y} a las {post.entrevista_hora:%H:%M}."
        cuerpo = (f"{hola}\n\n¡Buenas noticias! {o.empleador} quiere entrevistarte para el puesto «{o.titulo}».\n\n"
                  f"Fecha: {post.entrevista_fecha:%d/%m/%Y}\nHora: {post.entrevista_hora:%H:%M}\nModalidad: {modalidad}"
                  + (f"\nLugar o enlace: {post.entrevista_lugar}" if post.entrevista_lugar else "")
                  + f"{mensaje}{datos_contacto}\n\nLleva tu DNI. Si no puedes asistir, avísale al empleador con anticipación.")
    elif post.estado == Postulacion.Estado.SELECCIONADA:
        asunto = f"¡Tu postulación fue aceptada! – {o.titulo}"
        aviso = f"¡Felicitaciones! {o.empleador} aceptó tu postulación a «{o.titulo}»."
        cuerpo = (f"{hola}\n\n¡Felicitaciones! {o.empleador} aceptó tu postulación para el puesto «{o.titulo}»."
                  f"{mensaje}{datos_contacto}\n\nEl empleador se pondrá en contacto contigo para los siguientes pasos.")
    else:
        asunto = f"Respuesta a tu postulación – {o.titulo}"
        aviso = f"Tu postulación a «{o.titulo}» no fue seleccionada esta vez."
        cuerpo = (f"{hola}\n\nGracias por postular al puesto «{o.titulo}» en {o.empleador}. "
                  f"Esta vez tu postulación no fue seleccionada.{mensaje}\n\n"
                  "No te desanimes: hay más ofertas esperándote en TRABAJA +.")
    return asunto, aviso, cuerpo


@require_POST
@solo("empleador")
def responder(request, pk):
    """El empleador acepta, rechaza o cita a entrevista. Se avisa al postulante en la plataforma y por correo."""
    from django.utils import timezone as tz
    from .forms import RespuestaForm
    post = get_object_or_404(Postulacion, pk=pk, oferta__empresa=request.user.empresa)
    if post.estado == Postulacion.Estado.RETIRADA:
        messages.info(request, "El postulante retiró esta postulación.")
        return redirect("ofertas:postulantes", pk=post.oferta_id)
    form = RespuestaForm(request.POST)
    if not form.is_valid():
        for campo, errores in form.errors.items():
            for e in errores:
                messages.error(request, f"{form.fields[campo].label if campo in form.fields else ''}: {e}")
        return redirect(f"{reverse('ofertas:postulantes', args=[post.oferta_id])}#postulante-{post.pk}")
    d = form.cleaned_data
    nuevo = {"aceptar": Postulacion.Estado.SELECCIONADA, "rechazar": Postulacion.Estado.NO_SELECCIONADA,
             "entrevista": Postulacion.Estado.ENTREVISTA}[d["accion"]]
    post.respuesta_mensaje = d.get("mensaje", "")
    if nuevo == Postulacion.Estado.ENTREVISTA:
        post.entrevista_fecha, post.entrevista_hora = d["fecha"], d["hora"]
        post.entrevista_modalidad, post.entrevista_lugar = d["modalidad"], d.get("lugar", "")
    post.respondida_en = tz.now()
    post.save()
    post.cambiar_estado(nuevo, request.user, (d.get("mensaje") or "")[:200])
    asunto, aviso, cuerpo = _correo_respuesta(post)
    enviado = notificar(post.joven, aviso, reverse("ofertas:mis_postulaciones"), asunto=asunto,
                        cuerpo_correo=cuerpo, correo=post.correo or None)
    if enviado:
        post.correo_enviado_en = tz.now()
        post.save(update_fields=["correo_enviado_en"])
    registrar(request.user, "Respondió postulación", post, f"{post.get_estado_display()} · correo {'enviado' if enviado else 'no enviado'}")
    messages.success(request, f"Respuesta registrada: {post.get_estado_display()}. "
                              + ("Le enviamos un correo al postulante." if enviado else
                                 "Le avisamos en la plataforma (el envío de correos no está activo o no tiene correo)."))
    return redirect(f"{reverse('ofertas:postulantes', args=[post.oferta_id])}#postulante-{post.pk}")
