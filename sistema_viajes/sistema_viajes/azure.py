# Configuración específica para Azure
from .settings import *

DEBUG = False
ALLOWED_HOSTS = ['inruta-gcbcfkfhcsauh5d7.centralus-01.azurewebsites.net']


if 'django.middleware.gzip.GZipMiddleware' in MIDDLEWARE:
    MIDDLEWARE.remove('django.middleware.gzip.GZipMiddleware')


STATIC_URL = '/static/'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

# Logging para Azure
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}

# Configuración de seguridad adicional
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
