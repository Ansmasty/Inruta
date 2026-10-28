import os
from pathlib import Path
from decouple import config, Csv
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
# settings/base.py -> settings/ -> sistema_viajes/ -> sistema_viajes (root de app con manage.py)
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def cast_bool(value):
    """
    Convierte de forma segura strings de variables de entorno a booleano,
    evitando que valores imprevistos del entorno (como DEBUG=warn de NodeJS/VSCode)
    rompan la inicialización de Django.
    """
    if isinstance(value, bool):
        return value
    if not value:
        return False
    return str(value).strip().lower() in ('true', '1', 't', 'yes', 'y', 'si', 's')


# -----------------------------------------------------------------------------
# SEGURIDAD Y SECRETOS CORE
# -----------------------------------------------------------------------------
# Falla de forma inmediata al arrancar si falta SECRET_KEY en las variables de entorno.
SECRET_KEY = config('SECRET_KEY')

# DEBUG siempre es False por defecto por seguridad; solo local.py lo activa opcionalmente.
DEBUG = False

ALLOWED_HOSTS = []
CSRF_TRUSTED_ORIGINS = []


# -----------------------------------------------------------------------------
# DEFINICIÓN DE APLICACIONES
# -----------------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'usuarios',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'sistema_viajes.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'sistema_viajes.wsgi.application'
ASGI_APPLICATION = 'sistema_viajes.asgi.application'


# -----------------------------------------------------------------------------
# BASE DE DATOS (MYSQL)
# -----------------------------------------------------------------------------
# Las credenciales de BD no tienen valor por defecto para evitar arranques con configuración errónea.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST'),
        'PORT': config('DB_PORT', default='3306'),
        'OPTIONS': {
            'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            'ssl': {'ca': config('MYSQL_SSL_CA', default=None, cast=lambda x: x if x and x != 'None' else None)},
        },
    }
}


# -----------------------------------------------------------------------------
# VALIDACIÓN DE CONTRASEÑAS
# -----------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# -----------------------------------------------------------------------------
# INTERNACIONALIZACIÓN
# -----------------------------------------------------------------------------
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True


# -----------------------------------------------------------------------------
# ARCHIVOS MULTIMEDIA Y ESTÁTICOS BASE
# -----------------------------------------------------------------------------
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# -----------------------------------------------------------------------------
# AUTENTICACIÓN
# -----------------------------------------------------------------------------
AUTH_USER_MODEL = 'usuarios.Usuario'
LOGIN_URL = 'VistaInicioDeSesion'


# -----------------------------------------------------------------------------
# PARÁMETROS DE NEGOCIO Y NOTIFICACIONES
# -----------------------------------------------------------------------------
DEFAULT_FROM_EMAIL = config('CORREO_REMITENTE', default='no-reply@inruta.cl')
TIEMPO_TOKEN_ACTIVACION_MINUTOS = config(
    'TIEMPO_TOKEN_ACTIVACION_MINUTOS', default=24 * 60, cast=int
)
TIEMPO_TOKEN_RECUPERACION_MINUTOS = config(
    'TIEMPO_TOKEN_RECUPERACION_MINUTOS', default=60, cast=int
)

