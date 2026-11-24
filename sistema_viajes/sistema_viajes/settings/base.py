from pathlib import Path

from decouple import config


# Build paths inside the project like this: BASE_DIR / 'subdir'.
# settings/base.py -> settings/ -> sistema_viajes/ -> sistema_viajes (root)
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def cast_bool(value: object) -> bool:
    """Convierte de forma segura strings de variables de entorno a booleano."""
    if isinstance(value, bool):
        return value
    if not value:
        return False
    return str(value).strip().lower() in (
        'true', '1', 't', 'yes', 'y', 'si', 's',
    )


# -----------------------------------------------------------------------------
# SEGURIDAD Y SECRETOS CORE
# -----------------------------------------------------------------------------
# Falla al arrancar si falta SECRET_KEY en las variables de entorno.
SECRET_KEY = config('SECRET_KEY')

# DEBUG siempre es False por defecto; solo local.py lo activa opcionalmente.
DEBUG = False

ALLOWED_HOSTS: list[str] = []
CSRF_TRUSTED_ORIGINS: list[str] = []

# Numero de proxies confiables frente a la aplicacion (0 = conexion directa)
NUMERO_PROXIES_CONFIABLES = 0


# -----------------------------------------------------------------------------
# DEFINICION DE APLICACIONES
# -----------------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'nucleo',
    'cuentas',
    'viajes',
    'trazabilidad',
    'alertas',
    'reputacion',
    'administracion',
    'usuarios',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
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
                'nucleo.constantes.contexto_version_app',
            ],
        },
    },
]

WSGI_APPLICATION = 'sistema_viajes.wsgi.application'
ASGI_APPLICATION = 'sistema_viajes.asgi.application'


# -----------------------------------------------------------------------------
# BASE DE DATOS (MYSQL)
# -----------------------------------------------------------------------------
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
            'ssl': {
                'ca': config(
                    'MYSQL_SSL_CA',
                    default=None,
                    cast=lambda x: x if x and x != 'None' else None,
                ),
            },
        },
    }
}


# -----------------------------------------------------------------------------
# VALIDACION DE CONTRASENAS
# -----------------------------------------------------------------------------
_PREFIJO_VALIDADOR = 'django.contrib.auth.password_validation'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': f'{_PREFIJO_VALIDADOR}.UserAttributeSimilarityValidator'},
    {'NAME': f'{_PREFIJO_VALIDADOR}.MinimumLengthValidator'},
    {'NAME': f'{_PREFIJO_VALIDADOR}.CommonPasswordValidator'},
    {'NAME': f'{_PREFIJO_VALIDADOR}.NumericPasswordValidator'},
]


# -----------------------------------------------------------------------------
# INTERNACIONALIZACION
# -----------------------------------------------------------------------------
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True


# -----------------------------------------------------------------------------
# ARCHIVOS MULTIMEDIA Y ESTATICOS BASE
# -----------------------------------------------------------------------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# -----------------------------------------------------------------------------
# AUTENTICACION
# -----------------------------------------------------------------------------
AUTH_USER_MODEL = 'usuarios.Usuario'
LOGIN_URL = 'iniciar_sesion'


# -----------------------------------------------------------------------------
# PARAMETROS DE NEGOCIO Y NOTIFICACIONES
# -----------------------------------------------------------------------------
DEFAULT_FROM_EMAIL = config('CORREO_REMITENTE', default='no-reply@inruta.cl')
TIEMPO_TOKEN_ACTIVACION_MINUTOS = config(
    'TIEMPO_TOKEN_ACTIVACION_MINUTOS', default=24 * 60, cast=int
)
TIEMPO_TOKEN_RECUPERACION_MINUTOS = config(
    'TIEMPO_TOKEN_RECUPERACION_MINUTOS', default=60, cast=int
)


# -----------------------------------------------------------------------------
# REGISTRO DE EVENTOS (LOGGING TWELVE-FACTOR A STDOUT)
# -----------------------------------------------------------------------------
LOG_LEVEL = str(config('LOG_LEVEL', default='INFO')).strip().upper()

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'detallado': {
            'format': '%(asctime)s %(levelname)s %(name)s %(message)s',
            'datefmt': '%Y-%m-%dT%H:%M:%S%z',
        },
    },
    'handlers': {
        'consola': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stdout',
            'formatter': 'detallado',
        },
    },
    'root': {
        'handlers': ['consola'],
        'level': LOG_LEVEL,
    },
    'loggers': {
        'django': {
            'handlers': ['consola'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'django.request': {
            'handlers': ['consola'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'django.security': {
            'handlers': ['consola'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
        'usuarios': {
            'handlers': ['consola'],
            'level': LOG_LEVEL,
            'propagate': False,
        },
    },
}
