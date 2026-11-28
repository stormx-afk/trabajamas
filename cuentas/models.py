from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from ofertas.catalogos import ZONAS, RUBROS

validar_whatsapp = RegexValidator(r"^9\d{8}$", "Ingresa un celular peruano de 9 dígitos que empiece con 9.")
validar_ruc = RegexValidator(r"^(10|20)\d{9}$", "El RUC debe tener 11 dígitos y empezar con 10 o 20.")
validar_dni = RegexValidator(r"^\d{8}$", "El DNI debe tener 8 dígitos.")


class Usuario(AbstractUser):
    """Cuenta única para jóvenes, empleadores y moderadores.
    Se puede ingresar con correo o con número de WhatsApp (RF1)."""

    class Rol(models.TextChoices):
        JOVEN = "joven", "Joven que busca empleo"
        EMPLEADOR = "empleador", "Empleador / empresa"
        MODERADOR = "moderador", "Moderador (servidor del MTPE)"

    rol = models.CharField(max_length=12, choices=Rol.choices, default=Rol.JOVEN)
    email = models.EmailField("correo", unique=True, null=True, blank=True)
    whatsapp = models.CharField(max_length=9, unique=True, null=True, blank=True, validators=[validar_whatsapp])
    documento = models.CharField(
        "DNI o RUC", max_length=11, null=True, blank=True, db_index=True,
        help_text="Postulante: DNI. Empleador: RUC si es empresa o DNI si es persona natural.",
    )
    debe_cambiar_clave = models.BooleanField(
        default=False, help_text="Si es verdadero, al ingresar se le pide crear una contraseña nueva.")
    clave_inicial_huella = models.CharField(max_length=64, blank=True, editable=False,
                                            help_text="Huella (no la contraseña) de la última clave inicial aplicada.")
    identidad_verificada = models.DateTimeField(
        null=True, blank=True, help_text="Fecha en que el DNI/RUC se validó con RENIEC/SUNAT.")
    acepto_tratamiento_datos = models.DateTimeField(
        null=True, blank=True,
        help_text="Fecha en que aceptó el tratamiento de datos personales (Ley 29733).",
    )

    def save(self, *args, **kwargs):
        if not self.email:
            self.email = None
        if not self.whatsapp:
            self.whatsapp = None
        if not self.documento:
            self.documento = None
        if not self.username:
            prefijo = {"joven": "dni", "empleador": "doc"}.get(self.rol, "u")
            self.username = (f"{prefijo}-{self.documento}" if self.documento else None) or self.email or self.whatsapp
        super().save(*args, **kwargs)

    @property
    def nombre_protegido(self):
        """Para mostrar en pantalla sin exponer el nombre completo: «Cristian Cru****»."""
        from .privacidad import nombre_protegido
        perfil = getattr(self, "perfil", None) if self.rol == self.Rol.JOVEN else None
        if perfil is not None and perfil.nombres:
            return nombre_protegido(perfil.nombres, perfil.apellidos)
        return nombre_protegido(self.first_name, self.last_name)

    @property
    def es_joven(self):
        return self.rol == self.Rol.JOVEN

    @property
    def es_empleador(self):
        return self.rol == self.Rol.EMPLEADOR

    @property
    def es_moderador(self):
        return self.rol == self.Rol.MODERADOR or self.is_staff

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(fields=["documento", "rol"], name="documento_unico_por_rol"),
        ]

    def __str__(self):
        return self.get_full_name() or self.username


class PerfilJoven(models.Model):
    class Disponibilidad(models.TextChoices):
        COMPLETA = "completa", "Tiempo completo"
        MANANAS = "mananas", "Mañanas"
        TARDES = "tardes", "Tardes"
        NOCHES = "noches", "Noches"
        FINES = "fines", "Fines de semana"
        FLEXIBLE = "flexible", "Horario flexible"

    """Datos del joven que se usan para postular y generar el CV (RF2)."""

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="perfil")
    nombres = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=80)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    zona = models.CharField("zona (versión 1)", max_length=20, choices=ZONAS, blank=True)
    distrito = models.ForeignKey("ofertas.Distrito", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="+", verbose_name="distrito donde vives")
    sobre_mi = models.TextField("sobre mí", blank=True, max_length=600)
    formacion = models.TextField("formación", blank=True, help_text="Una línea por estudio. Ej.: Administración – UNA Puno (VI semestre)")
    experiencia = models.TextField(blank=True, help_text="Una línea por trabajo. Ej.: Vendedor – Tienda X (2025, 6 meses)")
    habilidades = models.TextField(blank=True, help_text="Separadas por comas. Ej.: Excel, atención al cliente, quechua")
    rubros_interes = models.CharField(max_length=200, blank=True)
    disponibilidad = models.CharField("disponibilidad de horario", max_length=10, choices=Disponibilidad.choices, blank=True)
    # Control del joven sobre qué datos ven los empleadores
    mostrar_whatsapp = models.BooleanField("mostrar mi WhatsApp a empleadores", default=True)
    mostrar_correo = models.BooleanField("mostrar mi correo a empleadores", default=True)
    mostrar_edad = models.BooleanField("mostrar mi edad", default=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "perfil de joven"
        verbose_name_plural = "perfiles de jóvenes"

    def __str__(self):
        return f"{self.nombres} {self.apellidos}"

    @property
    def edad(self):
        if not self.fecha_nacimiento:
            return None
        hoy = timezone.localdate()
        n = self.fecha_nacimiento
        return hoy.year - n.year - ((hoy.month, hoy.day) < (n.month, n.day))

    @property
    def completo(self):
        """Indicador 1: perfil completo = tiene formación, habilidades y lugar donde vive."""
        return bool(self.formacion.strip() and self.habilidades.strip() and (self.distrito_id or self.zona))

    def documento_actual(self, tipo):
        return self.usuario.documentos.filter(tipo=tipo).first()

    @property
    def lugar(self):
        if self.distrito_id:
            d = self.distrito
            return f"{d}, {d.provincia} – {d.provincia.departamento}"
        return f"{self.get_zona_display()}, Puno" if self.zona else ""

    def lineas(self, campo):
        return [l.strip() for l in getattr(self, campo).splitlines() if l.strip()]

    def lista_habilidades(self):
        return [h.strip() for h in self.habilidades.split(",") if h.strip()]


class Empresa(models.Model):
    """Empleador registrado. Sus ofertas solo se publican tras revisión (RF5)."""

    class TipoPersona(models.TextChoices):
        EMPRESA = "empresa", "Empresa (con RUC)"
        NATURAL = "natural", "Persona natural (con DNI)"

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="empresa")
    tipo_persona = models.CharField("tipo de empleador", max_length=8, choices=TipoPersona.choices,
                                    default=TipoPersona.EMPRESA)
    nombre = models.CharField("nombre comercial", max_length=120)
    razon_social = models.CharField("razón social o nombre (según SUNAT/RENIEC)", max_length=200, blank=True)
    ruc = models.CharField("RUC", max_length=11, blank=True, validators=[validar_ruc],
                           help_text="Opcional para negocios informales, pero acelera la verificación.")
    rubro = models.CharField(max_length=20, choices=RUBROS)
    zona = models.CharField(max_length=20, choices=ZONAS, blank=True)
    distrito = models.ForeignKey("ofertas.Distrito", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    estado_sunat = models.CharField("estado y condición en SUNAT", max_length=60, blank=True)
    validada_en = models.DateTimeField("datos validados con RENIEC/SUNAT el", null=True, blank=True)
    direccion = models.CharField("dirección", max_length=160, blank=True)
    contacto_nombre = models.CharField("persona de contacto", max_length=100)
    verificada = models.BooleanField(default=False)
    verificada_por = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    fecha_verificacion = models.DateTimeField(null=True, blank=True)
    verificacion_automatica = models.BooleanField(
        default=False, help_text="Verificado por la validación automática de DEMOSTRACIÓN (no por un moderador).")
    creada = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre


def _verificar(self, por=None, automatica=False):
    """Valida al empleador. Sus ofertas publicadas pasan solas de POR CONFIRMAR a CONFIRMADO."""
    self.verificada, self.verificada_por, self.fecha_verificacion = True, por, timezone.now()
    self.verificacion_automatica = automatica
    self.save(update_fields=["verificada", "verificada_por", "fecha_verificacion", "verificacion_automatica"])


Empresa.verificar = _verificar


class Documento(models.Model):
    """PDF del postulante (CV, título o constancia, certificados).
    Se guarda dentro de la base de datos (no en una carpeta pública): así no se pierde cuando el servidor
    se reinicia y solo se entrega a quien tiene permiso (el dueño, el empleador al que postuló o un moderador)."""

    class Tipo(models.TextChoices):
        CV = "cv", "Currículum vitae (CV)"
        TITULO = "titulo", "Constancia de egresado o título"
        CERTIFICADOS = "certificados", "Certificados de estudios o especialización"

    propietario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="documentos")
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    nombre_archivo = models.CharField(max_length=150)
    contenido = models.BinaryField()
    tamano = models.PositiveIntegerField("tamaño en bytes")
    paginas = models.PositiveSmallIntegerField(default=0)
    huella = models.CharField(max_length=64)
    subido = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-subido"]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.propietario}"

    @property
    def tamano_legible(self):
        return f"{self.tamano / 1024:.0f} KB" if self.tamano < 1024 * 1024 else f"{self.tamano / 1048576:.1f} MB"
