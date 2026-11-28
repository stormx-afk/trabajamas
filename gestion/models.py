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
