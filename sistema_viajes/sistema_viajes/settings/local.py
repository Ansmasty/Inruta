"""Configuracion de Django para entorno de desarrollo local.

Hereda de base.py y sobreescribe parametros especificos de depuracion.
"""
import copy
from typing import Any

from decouple import Csv, config

from .base import *  # noqa: F401, F403
from .base import BASE_DIR, LOGGING as _BASE_LOGGING, cast_bool

# Modo depuracion activo por defecto en desarrollo local
DEBUG = config('DEBUG', default=True, cast=cast_bool)

# En desarrollo local, el nivel por defecto es DEBUG cuando DEBUG es verdadero
LOG_LEVEL = (
    str(config('LOG_LEVEL', default='DEBUG' if DEBUG else 'INFO'))
    .strip()
    .upper()
)
LOGGING: dict[str, Any] = copy.deepcopy(_BASE_LOGGING)
LOGGING['root']['level'] = LOG_LEVEL
for _cfg_logger in LOGGING['loggers'].values():
    _cfg_logger['level'] = LOG_LEVEL

# Hosts permitidos para pruebas locales
ALLOWED_HOSTS = config(
    'ALLOWED_HOSTS',
    default='localhost,127.0.0.1,[::1]',
    cast=Csv(),
)

# Origenes confiables para CSRF en entorno local
CSRF_TRUSTED_ORIGINS = config(
    'CSRF_TRUSTED_ORIGINS',
    default='http://localhost:8000,http://127.0.0.1:8000',
    cast=Csv(),
)

# En entorno local se asume conexion directa sin proxies inversos
NUMERO_PROXIES_CONFIABLES = 0


# Configuracion de archivos estaticos locales
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Backend de correo para desarrollo: muestra correos en consola por defecto
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.console.EmailBackend',
)

# Integracion opcional con Brevo si se provee la clave para pruebas
CLAVE_API_BREVO = config('CLAVE_API_BREVO', default='')
if CLAVE_API_BREVO:
    ANYMAIL = {
        'BREVO_API_KEY': CLAVE_API_BREVO,
    }
    _backend_env = config('EMAIL_BACKEND', default=None)
    if _backend_env == 'anymail.backends.brevo.EmailBackend':
        EMAIL_BACKEND = 'anymail.backends.brevo.EmailBackend'
