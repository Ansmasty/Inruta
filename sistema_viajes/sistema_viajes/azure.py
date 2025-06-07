# Configuración específica para Azure
from .settings import *

import os

DEBUG = False

# Configuración simplificada para archivos estáticos
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Configuración de base de datos - Asegúrate de que las variables de entorno estén configuradas en Azure
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.environ.get('DB_NAME'),
        'USER': os.environ.get('DB_USER'),
        'PASSWORD': os.environ.get('DB_PASSWORD'),
        'HOST': os.environ.get('DB_HOST'),
        'PORT': os.environ.get('DB_PORT', '3306'),
        'OPTIONS': {
            'ssl': {'ssl-mode': 'required'}
        }
    }
}

# Configuraciones adaptadas para funcionamiento correcto
MIDDLEWARE = [m for m in MIDDLEWARE if m != 'django.middleware.gzip.GZipMiddleware']

# WhiteNoise para archivos estáticos
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

# Configuraciones de seguridad moderadas
SECURE_SSL_REDIRECT = False  # Cambia a True cuando estés seguro de que funciona
SESSION_COOKIE_SECURE = False  # Cambia a True cuando estés seguro de que funciona
CSRF_COOKIE_SECURE = False  # Cambia a True cuando estés seguro de que funciona

# Registro de errores
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': os.path.join(os.path.dirname(BASE_DIR), 'logs', 'django.log'),
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
}
