"""Configuracion de Django para entorno de produccion.

Hereda de base.py y aplica directivas estrictas de seguridad,
servido de archivos estaticos con WhiteNoise y secretos obligatorios.
"""
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401, F403
from .base import INSTALLED_APPS, MIDDLEWARE, cast_bool

# -----------------------------------------------------------------------------
# DIRECTIVAS DE SEGURIDAD ESTRICTA
# -----------------------------------------------------------------------------
# En produccion DEBUG DEBE ser siempre False bajo cualquier circunstancia.
DEBUG = False

# Dominios y origenes DEBEN provenir de variables de entorno.
ALLOWED_HOSTS = config('ALLOWED_HOSTS', cast=Csv())
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', cast=Csv())

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS no puede estar vacío en producción."
    )

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS no puede estar vacío en producción."
    )


# -----------------------------------------------------------------------------
# ALMACENAMIENTO Y ARCHIVOS ESTATICOS (WHITENOISE)
# -----------------------------------------------------------------------------
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': (
            'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}


# -----------------------------------------------------------------------------
# SERVICIO DE CORREO TRANSACCIONAL (BREVO)
# -----------------------------------------------------------------------------
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='anymail.backends.brevo.EmailBackend',
)
CLAVE_API_BREVO = config('CLAVE_API_BREVO')

ANYMAIL = {
    'BREVO_API_KEY': CLAVE_API_BREVO,
}


# -----------------------------------------------------------------------------
# SOPORTE CONTROLADO DE CORS (SOLO SI SE ESPECIFICAN ORIGENES EXTERNOS)
# -----------------------------------------------------------------------------
_cors_origins = [
    origen
    for origen in config('CORS_ALLOWED_ORIGINS', default='', cast=Csv())
    if origen
]
if _cors_origins:
    INSTALLED_APPS = ['corsheaders'] + INSTALLED_APPS
    MIDDLEWARE = ['corsheaders.middleware.CorsMiddleware'] + MIDDLEWARE
    CORS_ALLOWED_ORIGINS = _cors_origins
    CORS_ALLOW_ALL_ORIGINS = False
    CORS_ALLOW_CREDENTIALS = True


# -----------------------------------------------------------------------------
# HARDENING HTTP / SSL / COOKIES
# -----------------------------------------------------------------------------
SECURE_SSL_REDIRECT = config(
    'SECURE_SSL_REDIRECT', default=True, cast=cast_bool
)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

# HTTP Strict Transport Security (HSTS)
SECURE_HSTS_SECONDS = config(
    'SECURE_HSTS_SECONDS', default=31536000, cast=int
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Confianza en el encabezado X-Forwarded-Proto para proxys reversos (Azure)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Azure App Service Linux cuenta con 1 proxy inverso frontal confiable
NUMERO_PROXIES_CONFIABLES = config(
    'NUMERO_PROXIES_CONFIABLES', default=1, cast=int
)
