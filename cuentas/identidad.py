"""
Consulta de datos de identidad (RENIEC) y de contribuyentes (SUNAT).

Todo ocurre en el servidor: el navegador nunca ve el token ni llama a la API.
El proveedor se elige con la variable de entorno IDENTIDAD_PROVEEDOR.

Proveedores:
  - "decolecta": API privada https://api.decolecta.com (requiere token propio en DECOLECTA_TOKEN).
      RENIEC: GET /v1/reniec/dni?numero=XXXXXXXX
      SUNAT:  GET /v1/sunat/ruc?numero=XXXXXXXXXXX
  - Acceso oficial: RENIEC atiende el "Servicio de consultas en línea" solo a notarios, entidades públicas
    y personas jurídicas, previo convenio; las entidades del Estado (como el MTPE) acceden por la PIDE.
    Para usarlo basta con agregar aquí otra clase con los mismos dos métodos.

No hay datos simulados: si el proveedor no está configurado o no responde, se informa el error
y NO se crea la cuenta.
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)


class ErrorConsulta(Exception):
    mensaje = "No se pudo consultar el documento."


class NoEncontrado(ErrorConsulta):
    mensaje = "El número no existe en los registros oficiales."


class ServicioNoConfigurado(ErrorConsulta):
    mensaje = ("La consulta a RENIEC/SUNAT no está activada en este servidor. "
               "El administrador debe configurar el servicio de consulta.")


class ServicioNoDisponible(ErrorConsulta):
    mensaje = "El servicio de consulta no responde en este momento. Inténtalo en unos minutos."


@dataclass
class PersonaReniec:
    dni: str
    nombres: str
    apellido_paterno: str
    apellido_materno: str

    @property
    def apellidos(self):
        return f"{self.apellido_paterno} {self.apellido_materno}".strip()

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}".strip()


@dataclass
class ContribuyenteSunat:
    ruc: str
    razon_social: str
    estado: str
    condicion: str
    direccion: str
    ubigeo: str
    departamento: str
    provincia: str
    distrito: str

    @property
    def activo(self):
        return self.estado.upper() == "ACTIVO"

    @property
    def habido(self):
        return self.condicion.upper() == "HABIDO"


class Decolecta:
    BASE = "https://api.decolecta.com"

    def __init__(self, token):
        if not token:
            raise ServicioNoConfigurado()
        self.token = token

    def _get(self, ruta, numero):
        url = f"{self.BASE}{ruta}?{urllib.parse.urlencode({'numero': numero})}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}",
                                                   "Accept": "application/json", "User-Agent": "TrabajaMas/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=settings.IDENTIDAD_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 422):
                raise NoEncontrado() from e
            log.warning("Decolecta respondió %s en %s", e.code, ruta)  # 401/403: token; 429: límite
            raise ServicioNoDisponible() from e
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            log.warning("Decolecta no disponible: %s", e)
            raise ServicioNoDisponible() from e

    def dni(self, dni):
        d = self._get("/v1/reniec/dni", dni)
        if not d or d.get("error") or not d.get("first_name"):
            raise NoEncontrado()
        return PersonaReniec(dni=dni, nombres=d.get("first_name", "").strip(),
                             apellido_paterno=d.get("first_last_name", "").strip(),
                             apellido_materno=d.get("second_last_name", "").strip())

    def ruc(self, ruc):
        d = self._get("/v1/sunat/ruc", ruc)
        if not d or d.get("error") or not d.get("razon_social"):
            raise NoEncontrado()
        return ContribuyenteSunat(
            ruc=ruc, razon_social=d.get("razon_social", "").strip(), estado=(d.get("estado") or "").strip(),
            condicion=(d.get("condicion") or "").strip(), direccion=(d.get("direccion") or "").strip(),
            ubigeo=(d.get("ubigeo") or "").strip(), departamento=(d.get("departamento") or "").strip(),
            provincia=(d.get("provincia") or "").strip(), distrito=(d.get("distrito") or "").strip())


def _proveedor():
    if settings.IDENTIDAD_PROVEEDOR == "decolecta":
        return Decolecta(settings.DECOLECTA_TOKEN)
    raise ServicioNoConfigurado()


def consulta_activa():
    return bool(settings.IDENTIDAD_PROVEEDOR)


def consultar_dni(dni):
    clave = f"reniec-{dni}"
    if (guardado := cache.get(clave)) is not None:
        return guardado
    persona = _proveedor().dni(dni)
    cache.set(clave, persona, 60 * 60 * 24)
    return persona


def consultar_ruc(ruc):
    clave = f"sunat-{ruc}"
    if (guardado := cache.get(clave)) is not None:
        return guardado
    contribuyente = _proveedor().ruc(ruc)
    cache.set(clave, contribuyente, 60 * 60 * 6)
    return contribuyente


def limite_superado(request):
    """Evita que alguien use la plataforma para averiguar nombres probando muchos DNI."""
    ip = (request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR") or "").split(",")[0].strip()
    clave = f"consultas-ip-{ip}"
    n = cache.get(clave, 0)
    if n >= settings.IDENTIDAD_MAX_CONSULTAS_POR_HORA:
        return True
    cache.set(clave, n + 1, 60 * 60)
    return False
