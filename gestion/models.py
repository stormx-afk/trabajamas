from django.conf import settings
from django.db import models


class RegistroAuditoria(models.Model):
    """Cada acción importante queda registrada: quién, qué y cuándo (trazabilidad)."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    accion = models.CharField(max_length=60)
    objeto = models.CharField(max_length=160)
    detalle = models.CharField(max_length=300, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y %H:%M} · {self.usuario} · {self.accion} · {self.objeto}"


def registrar(usuario, accion, objeto, detalle=""):
    RegistroAuditoria.objects.create(
        usuario=usuario if getattr(usuario, "is_authenticated", False) else None,
        accion=accion, objeto=str(objeto)[:160], detalle=detalle[:300],
    )


class Notificacion(models.Model):
    """Avisos dentro de la plataforma (campana del menú)."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificaciones")
    texto = models.CharField(max_length=240)
    enlace = models.CharField(max_length=200, blank=True)
    leida = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
        verbose_name = "aviso"
        verbose_name_plural = "avisos"

    def __str__(self):
        return self.texto


def notificar(usuario, texto, enlace="", asunto=None):
    """Crea el aviso y, si el usuario tiene correo y el envío está activo, también lo manda por correo."""
    if not usuario:
        return None
    n = Notificacion.objects.create(usuario=usuario, texto=texto[:240], enlace=enlace[:200])
    if usuario.email:
        from django.conf import settings as conf
        from django.core.mail import send_mail
        from .correo import correo_activo
        if correo_activo():
            base = conf.SITIO_URL.rstrip("/") if getattr(conf, "SITIO_URL", "") else ""
            send_mail(asunto or "Tienes un aviso en TRABAJA +",
                      f"{texto}\n\n{base}{enlace}\n\n— TRABAJA +", None, [usuario.email], fail_silently=True)
    return n


class Encuesta(models.Model):
    """Encuesta de satisfacción (indicador 11 del plan)."""

    class Recomendaria(models.TextChoices):
        SI = "si", "Sí"
        TAL_VEZ = "tal_vez", "Tal vez"
        NO = "no", "No"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="encuestas")
    rol = models.CharField(max_length=12, blank=True)
    satisfaccion = models.PositiveSmallIntegerField("¿Qué tan satisfecho estás con TRABAJA +?")
    facilidad = models.PositiveSmallIntegerField("¿Qué tan fácil fue usarla?")
    recomendaria = models.CharField("¿Se la recomendarías a un amigo?", max_length=8, choices=Recomendaria.choices)
    comentario = models.CharField("¿Qué mejorarías?", max_length=500, blank=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]
