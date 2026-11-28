from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Empresa, validar_whatsapp
from .catalogos import NIVELES_ESTUDIO, FUENTES, JORNADAS, RUBROS, TIPOS_CONTRATO, TIPOS_EMPLEO, ZONAS

PALABRAS_MENORES = {"de", "del", "la", "las", "los", "y", "el", "en"}


def nombre_legible(texto):
    """'SAN ROMAN' -> 'San Roman'; 'PROVINCIA CONSTITUCIONAL DEL CALLAO' -> 'Provincia Constitucional del Callao'."""
    palabras = texto.lower().split()
    return " ".join(p if (i and p in PALABRAS_MENORES) else p.capitalize() for i, p in enumerate(palabras))


class Departamento(models.Model):
    """Ubigeo INEI. 24 departamentos + Provincia Constitucional del Callao."""
    codigo = models.CharField(max_length=2, primary_key=True)
    nombre = models.CharField(max_length=60)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        if self.codigo == "07":
            return "Callao (Provincia Constitucional)"
        return nombre_legible(self.nombre)


class Provincia(models.Model):
    codigo = models.CharField(max_length=4, primary_key=True)
    nombre = models.CharField(max_length=60)
    departamento = models.ForeignKey(Departamento, on_delete=models.PROTECT, related_name="provincias")

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return nombre_legible(self.nombre)


class Distrito(models.Model):
    codigo = models.CharField("ubigeo", max_length=6, primary_key=True)
    nombre = models.CharField(max_length=60)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT, related_name="distritos")

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return nombre_legible(self.nombre)

    @property
    def ubicacion_completa(self):
        return f"{self}, {self.provincia} – {self.provincia.departamento}"


class TipoEmpleo(models.Model):
    codigo = models.CharField(max_length=20, primary_key=True)
    nombre = models.CharField(max_length=40)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden"]
        verbose_name = "tipo de empleo"
        verbose_name_plural = "tipos de empleo"

    def __str__(self):
        return self.nombre


class OfertaQuerySet(models.QuerySet):
    def vigentes(self):
        """CONFIRMADAS: aprobadas por el moderador y sin vencer. Solo a estas se puede postular."""
        return self.filter(estado=Oferta.Estado.PUBLICADA, fecha_vencimiento__gte=timezone.localdate())

    def visibles(self):
        """Lo que ve el postulante: las CONFIRMADAS y las POR CONFIRMAR (pendientes de revisión del moderador
        que ya pasaron el control automático de contenido). Las rechazadas o sospechosas no se muestran."""
        return self.filter(models.Q(estado=Oferta.Estado.PUBLICADA)
                           | models.Q(estado=Oferta.Estado.REVISION, ia_decision="aprobar"),
                           fecha_vencimiento__gte=timezone.localdate())


class Oferta(models.Model):
    class Estado(models.TextChoices):
        REVISION = "revision", "Pendiente de revisión"
        PUBLICADA = "publicada", "Aprobada"
        RECHAZADA = "rechazada", "Rechazada"
        CERRADA = "cerrada", "Cerrada"

    empresa = models.ForeignKey(Empresa, null=True, blank=True, on_delete=models.CASCADE, related_name="ofertas",
                                help_text="Vacío si la registró un moderador desde una fuente externa.")
    nombre_empleador = models.CharField(max_length=120, blank=True,
                                        help_text="Solo para ofertas de fuente externa sin empresa registrada.")
    titulo = models.CharField("puesto", max_length=120)
    rubro = models.CharField(max_length=20, choices=RUBROS)
    distrito = models.ForeignKey(Distrito, null=True, blank=True, on_delete=models.PROTECT, related_name="ofertas",
                                 help_text="Ubicación del puesto (departamento, provincia y distrito).")
    zona = models.CharField("zona (versión 1)", max_length=20, choices=ZONAS, blank=True,
                            help_text="Campo antiguo de barrios de Puno; se mantiene solo para datos anteriores.")
    referencia = models.CharField("dirección o referencia", max_length=160, blank=True,
                                  help_text="Opcional. Ej.: Av. Grau 450, cerca del mercado central.")
    tipo_contrato = models.CharField("modalidad", max_length=15, choices=TIPOS_CONTRATO, default="empleo")
    tipos_empleo = models.ManyToManyField(TipoEmpleo, blank=True, related_name="ofertas", verbose_name="tipo de empleo")
    jornada = models.CharField("jornada laboral", max_length=10, choices=JORNADAS)

    class Nivel(models.TextChoices):
        PROFESIONAL = "profesional", "Profesional o técnico"
        OPERATIVO = "operativo", "Operativo o general"

    nivel = models.CharField("tipo de puesto", max_length=12, choices=Nivel.choices, default=Nivel.OPERATIVO,
                             help_text="Profesional o técnico: egresados, profesionales y técnicos. "
                                       "Operativo o general: no requiere formación universitaria o técnica.")
    requiere_cv = models.BooleanField("pedir CV (PDF)", default=False)
    requiere_titulo = models.BooleanField("pedir constancia de egresado o título (PDF)", default=False)
    requiere_certificados = models.BooleanField("pedir certificados de estudios o especialización (PDF)", default=False)
    requiere_experiencia = models.BooleanField("pedir experiencia laboral", default=False)
    sueldo = models.CharField("detalle del sueldo", max_length=60, blank=True,
                              help_text="Opcional. Ej.: + propinas, + comisiones, S/ 50 por día")
    sueldo_monto = models.PositiveIntegerField("salario mensual (S/)", null=True, blank=True,
                                               help_text="Monto mensual aproximado. Déjalo vacío si es a tratar.")
    horario = models.CharField(max_length=80, blank=True, help_text="Ej.: Lunes a sábado, 8:00 a. m. a 4:00 p. m.")
    nivel_estudios = models.CharField("nivel de estudios", max_length=15, choices=NIVELES_ESTUDIO, default="sin_requisito")
    experiencia_minima = models.CharField("experiencia que pides", max_length=120, blank=True,
                                          help_text="Ej.: 1 año en atención al cliente. Vacío si no se necesita.")
    correo_contacto = models.EmailField("correo de contacto", blank=True,
                                        help_text="Opcional. Si lo dejas vacío se usa el correo de tu cuenta.")
    vacantes = models.PositiveSmallIntegerField(default=1)
    descripcion = models.TextField("descripción del trabajo")
    requisitos = models.TextField(blank=True)
    contacto_whatsapp = models.CharField("WhatsApp de contacto", max_length=9, blank=True, validators=[validar_whatsapp])
    fuente = models.CharField("origen de la oferta", max_length=15, choices=FUENTES, default="plataforma")
    fuente_detalle = models.CharField(
        "detalle del origen", max_length=150, blank=True,
        help_text="Nombre del grupo o página, lugar del aviso, entidad y código de convocatoria, etc.")
    enlace_fuente = models.URLField("enlace de la publicación original", blank=True)
    fecha_publicacion_original = models.DateField("publicada originalmente el", null=True, blank=True)
    fecha_vencimiento = models.DateField("vence el")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.REVISION)
    motivo_rechazo = models.CharField(max_length=300, blank=True)
    ia_decision = models.CharField("decisión de la IA", max_length=10, blank=True)
    ia_motivos = models.TextField("observaciones de la IA", blank=True)
    ia_riesgo = models.PositiveSmallIntegerField("riesgo según la IA (0-100)", null=True, blank=True)
    ia_revisada_en = models.DateTimeField(null=True, blank=True)
    es_ejemplo = models.BooleanField(default=False, help_text="Oferta ficticia para la demostración.")
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="ofertas_creadas")
    revisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    fecha_revision = models.DateTimeField("fecha de aprobación o rechazo", null=True, blank=True)
    enviada_en = models.DateTimeField("fecha de envío a revisión", null=True, blank=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    objects = OfertaQuerySet.as_manager()

    class Meta:
        ordering = ["-creada"]
        indexes = [models.Index(fields=["estado", "fecha_vencimiento"]), models.Index(fields=["rubro", "jornada"])]

    def __str__(self):
        return f"{self.titulo} – {self.empleador}"

    def get_absolute_url(self):
        return reverse("ofertas:detalle", args=[self.pk])

    @property
    def empleador(self):
        """Nombre público del empleador. Si es una persona natural sin nombre comercial propio,
        no se muestra su nombre completo sino el protegido («Rosa Mam****»)."""
        if self.empresa:
            from cuentas.privacidad import _limpiar, nombre_protegido
            e = self.empresa
            if e.tipo_persona == "natural" and _limpiar(e.nombre).upper() == _limpiar(e.razon_social).upper():
                return nombre_protegido(e.razon_social)
            return e.nombre
        return self.nombre_empleador or "Empleador no indicado"

    @property
    def vigente(self):
        return self.estado == self.Estado.PUBLICADA and self.fecha_vencimiento >= timezone.localdate()

    @property
    def verificada(self):
        return bool(self.empresa and self.empresa.verificada)

    @property
    def confirmada(self):
        """CONFIRMADO solo cuando un moderador aprobó la publicación (estado Aprobada).
        POR CONFIRMAR: está pendiente de revisión del moderador; se ve, pero no se puede postular."""
        return self.estado == self.Estado.PUBLICADA

    @property
    def visible(self):
        """Se muestra a los postulantes (CONFIRMADO o POR CONFIRMAR) y no venció."""
        if self.fecha_vencimiento < timezone.localdate():
            return False
        return self.estado == self.Estado.PUBLICADA or (self.estado == self.Estado.REVISION and self.ia_decision == "aprobar")

    @property
    def revisada_por_demo(self):
        return bool(self.revisado_por_id and (self.revisado_por.email or "").endswith("@demo.trabajamas"))

    @property
    def etiqueta_confirmacion(self):
        return "CONFIRMADO" if self.confirmada else "POR CONFIRMAR"

    @property
    def es_revision_demo(self):
        return "demostración" in (self.ia_motivos or "").split("\n", 1)[0].lower()

    def lista_ia_motivos(self):
        return [m for m in self.ia_motivos.splitlines() if m.strip()]

    @property
    def iniciales(self):
        palabras = [p for p in self.empleador.replace("(", " ").split() if p[:1].isalpha()]
        return "".join(p[0] for p in palabras[:2]).upper() or "T+"

    @property
    def color_avatar(self):
        colores = ["#1d3a6e", "#d62828", "#2a9d8f", "#e09f3e", "#6a4c93", "#277da1", "#9c6644", "#43aa8b"]
        return colores[sum(map(ord, self.empleador)) % len(colores)]

    @property
    def dias_restantes(self):
        return (self.fecha_vencimiento - timezone.localdate()).days

    @property
    def es_nueva(self):
        return (timezone.now() - self.creada).days < 3

    @property
    def lugar_corto(self):
        if self.distrito_id:
            return f"{self.distrito}, {self.distrito.provincia.departamento}"
        return self.lugar

    @property
    def lugar(self):
        if self.distrito_id:
            d = self.distrito
            dep = d.provincia.departamento
            return f"{d} – {dep}" if d.nombre == d.provincia.nombre else f"{d}, {d.provincia} – {dep}"
        return self.get_zona_display() or "Lugar no indicado"

    @property
    def sueldo_texto(self):
        """Salario para mostrar: monto mensual y su detalle, o «A tratar»."""
        if self.sueldo_monto:
            base = f"S/ {self.sueldo_monto:,} mensual"
            return f"{base} {self.sueldo}".strip() if self.sueldo and not self.sueldo.lower().startswith("s/") else base
        return self.sueldo or "A tratar"

    @property
    def ciudad(self):
        return self.distrito.provincia.nombre if self.distrito_id else ""

    @property
    def es_profesional(self):
        return self.nivel == self.Nivel.PROFESIONAL

    def documentos_pedidos(self):
        """Lista de lo que debe presentar el postulante, para mostrarla en la oferta."""
        lista = ["DNI (ya validado al ingresar)", "Nombres y apellidos", "Celular y correo"]
        if self.requiere_cv:
            lista.append("CV actualizado (PDF)")
        if self.requiere_titulo:
            lista.append("Constancia de egresado o título (PDF)")
        if self.requiere_certificados:
            lista.append("Certificados de estudios o especialización (PDF)")
        lista.append("Experiencia laboral" if self.requiere_experiencia else "Experiencia laboral (si tienes)")
        if not self.es_profesional:
            lista.append("Disponibilidad de horario")
        return lista

    @property
    def es_practica(self):
        return self.tipo_contrato != "empleo"


class Postulacion(models.Model):
    class Estado(models.TextChoices):
        ENVIADA = "enviada", "Enviada"
        VISTA = "vista", "Vista por el empleador"
        ENTREVISTA = "entrevista", "Citado a entrevista"
        SELECCIONADA = "seleccionada", "Aceptada"
        NO_SELECCIONADA = "no_seleccionada", "No seleccionada"
        RETIRADA = "retirada", "Retirada por el postulante"

    FINALES = ("seleccionada", "no_seleccionada", "retirada")

    oferta = models.ForeignKey(Oferta, on_delete=models.CASCADE, related_name="postulaciones")
    joven = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="postulaciones")
    mensaje = models.TextField("mensaje al empleador", blank=True, max_length=500)
    estado = models.CharField(max_length=16, choices=Estado.choices, default=Estado.ENVIADA)
    # Datos presentados al postular (copia del momento)
    celular = models.CharField(max_length=9, blank=True)
    correo = models.EmailField(blank=True)
    disponibilidad = models.CharField(max_length=10, blank=True)
    experiencia = models.TextField(blank=True, max_length=1500)
    cv = models.ForeignKey("cuentas.Documento", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    titulo = models.ForeignKey("cuentas.Documento", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    certificados = models.ForeignKey("cuentas.Documento", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # Respuesta del empleador
    respuesta_mensaje = models.TextField("mensaje del empleador", blank=True, max_length=1000)
    entrevista_fecha = models.DateField(null=True, blank=True)
    entrevista_hora = models.TimeField(null=True, blank=True)
    entrevista_modalidad = models.CharField(max_length=12, blank=True, choices=[
        ("presencial", "Presencial"), ("virtual", "Virtual (videollamada)"), ("telefonica", "Por teléfono")])
    entrevista_lugar = models.CharField("lugar o enlace", max_length=200, blank=True)
    respondida_en = models.DateTimeField(null=True, blank=True)
    correo_enviado_en = models.DateTimeField(null=True, blank=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creada"]
        constraints = [models.UniqueConstraint(fields=["oferta", "joven"], name="una_postulacion_por_oferta")]

    def __str__(self):
        return f"{self.joven} → {self.oferta.titulo}"

    @property
    def se_puede_retirar(self):
        return self.estado not in self.FINALES

    def cambiar_estado(self, nuevo, usuario, nota=""):
        self.estado = nuevo
        self.save(update_fields=["estado", "actualizada"])
        HistorialPostulacion.objects.create(postulacion=self, estado=nuevo, cambiado_por=usuario, nota=nota)


class HistorialPostulacion(models.Model):
    """Trazabilidad: quién cambió el estado y cuándo (RF4)."""

    postulacion = models.ForeignKey(Postulacion, on_delete=models.CASCADE, related_name="historial")
    estado = models.CharField(max_length=16, choices=Postulacion.Estado.choices)
    cambiado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    nota = models.CharField(max_length=200, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha"]


class Reporte(models.Model):
    """Un usuario avisa que una oferta parece falsa o tiene problemas."""

    class Motivo(models.TextChoices):
        FALSA = "falsa", "Parece falsa o estafa"
        COBRO = "cobro", "Piden dinero para postular"
        VENCIDA = "vencida", "Ya no está disponible"
        ABUSIVA = "abusiva", "Condiciones abusivas o ilegales"
        OTRO = "otro", "Otro"

    oferta = models.ForeignKey(Oferta, on_delete=models.CASCADE, related_name="reportes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    motivo = models.CharField(max_length=10, choices=Motivo.choices)
    detalle = models.CharField(max_length=300, blank=True)
    atendido = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["atendido", "-creado"]


class VistaOferta(models.Model):
    """Postulante que abrió la oferta (uno por persona): son los «interesados» del panel del empleador."""

    oferta = models.ForeignKey(Oferta, on_delete=models.CASCADE, related_name="vistas")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["oferta", "usuario"], name="una_vista_por_persona")]


class Opinion(models.Model):
    """Opinión de un postulante sobre su experiencia con un empleador y su proceso de selección.
    Solo puede opinar quien postuló a una oferta de ese empleador. Se publica después de la moderación."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "En revisión"
        APROBADA = "aprobada", "Publicada"
        RECHAZADA = "rechazada", "No publicada"

    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="opiniones")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="opiniones")
    calificacion = models.PositiveSmallIntegerField("calificación (1 a 5)")
    texto = models.TextField("tu experiencia", max_length=800)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    motivo = models.CharField("motivo de la moderación", max_length=200, blank=True)
    es_ejemplo = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
        constraints = [models.UniqueConstraint(fields=["empresa", "autor"], name="una_opinion_por_empresa")]

    @property
    def autor_publico(self):
        """Nombre protegido: «Cristian Cru****» (primer nombre y 3 letras del apellido paterno)."""
        return self.autor.nombre_protegido

    @property
    def estrellas(self):
        return "★" * self.calificacion + "☆" * (5 - self.calificacion)
