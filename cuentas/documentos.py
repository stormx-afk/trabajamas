"""Validación, guardado y entrega segura de documentos PDF."""
import hashlib
import io

from django import forms
from django.http import HttpResponse

TAMANO_MAXIMO = 5 * 1024 * 1024  # 5 MB


def validar_pdf(archivo):
    """Comprueba que sea un PDF real que se puede abrir. Devuelve (contenido, paginas)."""
    if archivo.size > TAMANO_MAXIMO:
        raise forms.ValidationError("El archivo pesa más de 5 MB. Comprímelo o escanéalo en menor calidad.")
    contenido = archivo.read()
    if not archivo.name.lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise forms.ValidationError("Solo se aceptan archivos PDF.")
    try:
        from pypdf import PdfReader
        lector = PdfReader(io.BytesIO(contenido))
        if lector.is_encrypted and not lector.decrypt(""):
            raise forms.ValidationError("El PDF tiene contraseña. Súbelo sin contraseña.")
        paginas = len(lector.pages)
        lector.pages[0].extract_text()  # obliga a leer la primera página
    except forms.ValidationError:
        raise
    except Exception:
        raise forms.ValidationError("No se pudo abrir el PDF: parece dañado. Vuelve a exportarlo e inténtalo otra vez.")
    if paginas == 0:
        raise forms.ValidationError("El PDF no tiene páginas.")
    return contenido, paginas


class CampoPDF(forms.FileField):
    widget = forms.ClearableFileInput

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("help_text", "Solo PDF, máximo 5 MB.")
        super().__init__(*args, **kwargs)
        self.widget.attrs.update({"accept": "application/pdf,.pdf"})

    def clean(self, data, initial=None):
        archivo = super().clean(data, initial)
        if archivo and hasattr(archivo, "read"):
            contenido, paginas = validar_pdf(archivo)
            archivo.contenido_validado, archivo.paginas_validadas = contenido, paginas
        return archivo


def guardar_documento(usuario, tipo, archivo):
    from .models import Documento
    contenido = archivo.contenido_validado
    nombre = archivo.name.rsplit("/", 1)[-1][:150]
    return Documento.objects.create(propietario=usuario, tipo=tipo, nombre_archivo=nombre, contenido=contenido,
                                    tamano=len(contenido), paginas=archivo.paginas_validadas,
                                    huella=hashlib.sha256(contenido).hexdigest())


def puede_ver(usuario, documento):
    """Dueño, moderador, o empleador de una oferta a la que se postuló con ese documento."""
    if not usuario.is_authenticated:
        return False
    if documento.propietario_id == usuario.id or usuario.es_moderador:
        return True
    if usuario.es_empleador and hasattr(usuario, "empresa"):
        from django.db.models import Q
        from ofertas.models import Postulacion
        return Postulacion.objects.filter(oferta__empresa=usuario.empresa).filter(
            Q(cv=documento) | Q(titulo=documento) | Q(certificados=documento)).exists()
    return False


def respuesta_pdf(documento, descargar=False):
    r = HttpResponse(bytes(documento.contenido), content_type="application/pdf")
    nombre = documento.nombre_archivo.replace('"', "")
    r["Content-Disposition"] = f'{"attachment" if descargar else "inline"}; filename="{nombre}"'
    r["X-Content-Type-Options"] = "nosniff"
    r["Cache-Control"] = "private, no-store"
    return r
