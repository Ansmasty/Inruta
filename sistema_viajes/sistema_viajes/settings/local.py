"""
Configuración de Django para entorno de desarrollo local.
Hereda de base.py y sobreescribe parámetros específicos de depuración y testing.
"""
import os
from decouple import config, Csv
from .base import *  # noqa: F401, F403
from .base import BASE_DIR, cast_bool

# Modo depuración activo por defecto en desarrollo local
DEBUG = config('DEBUG', default=True, cast=cast_bool)

# Hosts permitidos para pruebas locales
ALLOWED_HOSTS = config(
    'ALLOWED_HOSTS',
    default='localhost,127.0.0.1,[::1]',
    cast=Csv()
)

# Orígenes confiables para CSRF en entorno local
CSRF_TRUSTED_ORIGINS = config(
    'CSRF_TRUSTED_ORIGINS',
    default='http://localhost:8000,http://127.0.0.1:8000',
    cast=Csv()
)

# Configuración de archivos estáticos locales
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]

# Backend de correo para desarrollo: muestra correos en consola por defecto
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.console.EmailBackend'
)

# Integración opcional con Brevo si se provee la clave para pruebas
CLAVE_API_BREVO = config('CLAVE_API_BREVO', default='')
if CLAVE_API_BREVO:
    ANYMAIL = {
        'BREVO_API_KEY': CLAVE_API_BREVO,
    }
    if config('EMAIL_BACKEND', default=None) == 'anymail.backends.brevo.EmailBackend':
        EMAIL_BACKEND = 'anymail.backends.brevo.EmailBackend'

