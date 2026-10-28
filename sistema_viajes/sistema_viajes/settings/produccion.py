"""
Configuración de Django para entorno de producción.
Hereda de base.py y aplica directivas estrictas de seguridad, almacenamiento en la nube y secretos obligatorios.
"""
from decouple import config, Csv
from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F401, F403
from .base import INSTALLED_APPS, MIDDLEWARE, cast_bool

# -----------------------------------------------------------------------------
# DIRECTIVAS DE SEGURIDAD ESTRICTA
# -----------------------------------------------------------------------------
# En producción DEBUG DEBE ser siempre False bajo cualquier circunstancia.
DEBUG = False

# Dominios y orígenes DEBEN provenir de variables de entorno sin valores por defecto.
# Ejemplo: ALLOWED_HOSTS=inruta.me,www.inruta.me
ALLOWED_HOSTS = config('ALLOWED_HOSTS', cast=Csv())

# Ejemplo: CSRF_TRUSTED_ORIGINS=https://inruta.me,https://www.inruta.me
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', cast=Csv())

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS no puede estar vacío en producción.")

if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS no puede estar vacío en producción.")


# -----------------------------------------------------------------------------
# ALMACENAMIENTO EN LA NUBE (AZURE BLOB STORAGE)
# -----------------------------------------------------------------------------
# Las credenciales de Azure DEBEN ser provistas por el entorno (App Service / Key Vault).
INSTALLED_APPS = INSTALLED_APPS + ['storages']

DEFAULT_FILE_STORAGE = 'storages.backends.azure_storage.AzureStorage'
STATICFILES_STORAGE = 'storages.backends.azure_storage.AzureStorage'

AZURE_ACCOUNT_NAME = config('AZURE_ACCOUNT_NAME')
AZURE_ACCOUNT_KEY = config('AZURE_ACCOUNT_KEY')
AZURE_CONTAINER = config('AZURE_CONTAINER', default='static')
AZURE_CUSTOM_DOMAIN = f'{AZURE_ACCOUNT_NAME}.blob.core.windows.net'

STATIC_URL = f'https://{AZURE_CUSTOM_DOMAIN}/{AZURE_CONTAINER}/'


# -----------------------------------------------------------------------------
# SERVICIO DE CORREO TRANSACCIONAL (BREVO)
# -----------------------------------------------------------------------------
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='anymail.backends.brevo.EmailBackend'
)
CLAVE_API_BREVO = config('CLAVE_API_BREVO')

ANYMAIL = {
    'BREVO_API_KEY': CLAVE_API_BREVO,
}


# -----------------------------------------------------------------------------
# SOPORTE CONTROLADO DE CORS (SOLO SI SE ESPECIFICAN ORÍGENES EXTERNOS)
# -----------------------------------------------------------------------------
# La aplicación renderiza en servidor. Si en el futuro se conecta un cliente externo (ej. App Móvil),
# se deben registrar explícitamente los orígenes permitidos en CORS_ALLOWED_ORIGINS.
_cors_origins = [o for o in config('CORS_ALLOWED_ORIGINS', default='', cast=Csv()) if o]
if _cors_origins:
    INSTALLED_APPS = ['corsheaders'] + INSTALLED_APPS
    MIDDLEWARE = ['corsheaders.middleware.CorsMiddleware'] + MIDDLEWARE
    CORS_ALLOWED_ORIGINS = _cors_origins
    CORS_ALLOW_ALL_ORIGINS = False
    CORS_ALLOW_CREDENTIALS = True


# -----------------------------------------------------------------------------
# HARDENING HTTP / SSL / COOKIES
# -----------------------------------------------------------------------------
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=True, cast=cast_bool)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

# HTTP Strict Transport Security (HSTS)
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=31536000, cast=int)  # 1 año
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Confianza en el encabezado X-Forwarded-Proto para proxys reversos (Azure App Service)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

