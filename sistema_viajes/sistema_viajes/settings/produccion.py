"""Configuracion de Django para entorno de produccion.

Hereda de base.py y aplica directivas estrictas de seguridad,
servido de archivos estaticos con WhiteNoise y secretos obligatorios.
"""
import os

from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401, F403
from .base import DATABASES, INSTALLED_APPS, MIDDLEWARE, cast_bool

# -----------------------------------------------------------------------------
# DIRECTIVAS DE SEGURIDAD ESTRICTA
# -----------------------------------------------------------------------------
# En produccion DEBUG DEBE ser siempre False bajo cualquier circunstancia.
DEBUG = False

# Dominios y origenes permitidos en Azure App Service / Produccion
_host_defecto_azure: str = config(
    'WEBSITE_HOSTNAME', default='inruta.azurewebsites.net'
)

_hosts_candidatos: list[str] = [
    host
    for host in config(
        'ALLOWED_HOSTS', default=_host_defecto_azure, cast=Csv()
    )
    if host
]
if _host_defecto_azure and _host_defecto_azure not in _hosts_candidatos:
    _hosts_candidatos.append(_host_defecto_azure)

ALLOWED_HOSTS: list[str] = _hosts_candidatos

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "ALLOWED_HOSTS no puede estar vacío en producción."
    )

_origen_defecto_azure: str = (
    f'https://{_host_defecto_azure}' if _host_defecto_azure else ''
)

_origenes_candidatos: list[str] = [
    origen
    for origen in config(
        'CSRF_TRUSTED_ORIGINS', default=_origen_defecto_azure, cast=Csv()
    )
    if origen
]
if (
    _origen_defecto_azure
    and _origen_defecto_azure not in _origenes_candidatos
):
    _origenes_candidatos.append(_origen_defecto_azure)

CSRF_TRUSTED_ORIGINS: list[str] = _origenes_candidatos

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS no puede estar vacío en producción."
    )


# -----------------------------------------------------------------------------
# CONFIGURACION SSL PARA MYSQL (AZURE DATABASE FOR MYSQL)
# -----------------------------------------------------------------------------
_rutas_ca_estandar: tuple[str, ...] = (
    '/etc/ssl/certs/ca-certificates.crt',
    '/etc/pki/tls/certs/ca-bundle.crt',
    '/etc/ssl/ca-bundle.pem',
)


def _obtener_ruta_ssl_ca() -> str | None:
    """Retorna la ruta al certificado CA para conexion SSL con MySQL."""
    ruta_personalizada: str | None = config(
        'MYSQL_SSL_CA',
        default=None,
        cast=lambda valor: valor if valor and valor != 'None' else None,
    )
    if ruta_personalizada:
        return ruta_personalizada

    for ruta_candidata in _rutas_ca_estandar:
        if os.path.exists(ruta_candidata):
            return ruta_candidata

    return None


_ruta_ca_mysql: str | None = _obtener_ruta_ssl_ca()
if _ruta_ca_mysql:
    DATABASES['default']['OPTIONS'].setdefault('ssl', {})['ca'] = (
        _ruta_ca_mysql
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
