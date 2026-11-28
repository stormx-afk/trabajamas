from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from ofertas.catalogos import ZONAS, RUBROS

validar_whatsapp = RegexValidator(r"^9\d{8}$", "Ingresa un celular peruano de 9 dígitos que empiece con 9.")
validar_ruc = RegexValidator(r"^(10|20)\d{9}$", "El RUC debe tener 11 dígitos y empezar con 10 o 20.")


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
    acepto_tratamiento_datos = models.DateTimeField(
        null=True, blank=True,
        help_text="Fecha en que aceptó el tratamiento de datos personales (Ley 29733).",
    )

    def save(self, *args, **kwargs):
        if not self.email:
            self.email = None
        if not self.whatsapp:
            self.whatsapp = None
        if not self.username:
            self.username = self.email or self.whatsapp
        super().save(*args, **kwargs)

    @property
    def es_joven(self):
        return self.rol == self.Rol.JOVEN

    @property
    def es_empleador(self):
        return self.rol == self.Rol.EMPLEADOR

    @property
    def es_moderador(self):
        return self.rol == self.Rol.MODERADOR or self.is_staff

    def __str__(self):
        return self.get_full_name() or self.username


class PerfilJoven(models.Model):
    """Datos del joven que se usan para postular y generar el CV (RF2)."""

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="perfil")
    nombres = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=80)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    zona = models.CharField("zona donde vives", max_length=20, choices=ZONAS, blank=True)
    sobre_mi = models.TextField("sobre mí", blank=True, max_length=600)
    formacion = models.TextField("formación", blank=True, help_text="Una línea por estudio. Ej.: Administración – UNA Puno (VI semestre)")
    experiencia = models.TextField(blank=True, help_text="Una línea por trabajo. Ej.: Vendedor – Tienda X (2025, 6 meses)")
    habilidades = models.TextField(blank=True, help_text="Separadas por comas. Ej.: Excel, atención al cliente, quechua")
    rubros_interes = models.CharField(max_length=200, blank=True)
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
        """Indicador 1: perfil completo = tiene formación, habilidades y zona."""
        return bool(self.formacion.strip() and self.habilidades.strip() and self.zona)

    def lineas(self, campo):
        return [l.strip() for l in getattr(self, campo).splitlines() if l.strip()]

    def lista_habilidades(self):
        return [h.strip() for h in self.habilidades.split(",") if h.strip()]


class Empresa(models.Model):
    """Empleador registrado. Sus ofertas solo se publican tras revisión (RF5)."""

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="empresa")
    nombre = models.CharField("nombre comercial", max_length=120)
    ruc = models.CharField("RUC", max_length=11, blank=True, validators=[validar_ruc],
                           help_text="Opcional para negocios informales, pero acelera la verificación.")
    rubro = models.CharField(max_length=20, choices=RUBROS)
    zona = models.CharField(max_length=20, choices=ZONAS)
    direccion = models.CharField("dirección", max_length=160, blank=True)
    contacto_nombre = models.CharField("persona de contacto", max_length=100)
    verificada = models.BooleanField(default=False)
    verificada_por = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    fecha_verificacion = models.DateTimeField(null=True, blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre
