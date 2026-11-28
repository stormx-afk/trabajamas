"""
Configuración de Trabaja+.
En desarrollo usa SQLite; en producción (Render) usa PostgreSQL vía DATABASE_URL.
"""
import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "clave-solo-para-desarrollo-cambiar-en-produccion")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,.onrender.com").split(",")
CSRF_TRUSTED_ORIGINS = ["https://*.onrender.com"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "cuentas",
    "ofertas",
    "gestion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "cuentas.middleware.CambioDeClaveObligatorio",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "gestion.contexto.avisos",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600
    )
}

AUTH_USER_MODEL = "cuentas.Usuario"
AUTHENTICATION_BACKENDS = ["cuentas.backends.CorreoOWhatsappBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
                    if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "cuentas:ingreso_dni"
LOGIN_REDIRECT_URL = "inicio"
LOGOUT_REDIRECT_URL = "portada"

# Seguridad en producción
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600

# Consulta de identidad (RENIEC) y contribuyentes (SUNAT).
# Las credenciales SOLO se leen del servidor (variables de entorno); nunca llegan al navegador.
#   IDENTIDAD_PROVEEDOR = "decolecta"  -> API privada api.decolecta.com (token en DECOLECTA_TOKEN)
#   IDENTIDAD_PROVEEDOR = ""           -> consulta desactivada: no se pueden registrar DNI/RUC nuevos
IDENTIDAD_PROVEEDOR = os.environ.get("IDENTIDAD_PROVEEDOR", "decolecta" if os.environ.get("DECOLECTA_TOKEN") else "")
DECOLECTA_TOKEN = os.environ.get("DECOLECTA_TOKEN", "")
IDENTIDAD_TIMEOUT = 8  # segundos
IDENTIDAD_MAX_CONSULTAS_POR_HORA = int(os.environ.get("IDENTIDAD_MAX_CONSULTAS_POR_HORA", "10"))

# Correo: API HTTP de Brevo (Render gratis bloquea SMTP). Sin clave, no se envía nada.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
CORREO_REMITENTE = os.environ.get("CORREO_REMITENTE", "")
EMAIL_BACKEND = "gestion.correo.BrevoBackend"
DEFAULT_FROM_EMAIL = CORREO_REMITENTE or "no-responder@trabajamas.local"
PASSWORD_RESET_TIMEOUT = 60 * 60 * 2  # el enlace para cambiar la contraseña vale 2 horas

# Número de WhatsApp que se muestra en las ofertas simuladas (de ejemplo). Vacío = no se muestra el botón.
WHATSAPP_DEMO = os.environ.get("WHATSAPP_DEMO", "")
SITIO_URL = os.environ.get("SITIO_URL", "https://trabajamas.onrender.com")

# Moderación de ofertas con IA (Claude, de Anthropic). Sin clave: las ofertas quedan pendientes de revisión humana.
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
IA_MODELO = os.environ.get("IA_MODELO", "claude-haiku-5-5")

# Modo demostración (presentación en clase). Activado por defecto; para uso real poner MODO_DEMO=0 en Render.
#  - Carga 25 ofertas de demostración (Juliaca, Arequipa, Cusco), marcadas como tales.
#  - Si la IA de Anthropic no está conectada, las ofertas se revisan con reglas automáticas de demostración
#    (claramente identificadas) en lugar de quedar pendientes.
MODO_DEMO = os.environ.get("MODO_DEMO", "1") == "1"
