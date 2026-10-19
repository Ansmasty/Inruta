import os
from pathlib import Path
from decouple import config, Csv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY', default='django-insecure-dh*%03&o%nmw=rj6jd5vewgsk(a@-pa3p#%v#b(ejxwe3yzp4-')

def _cast_bool(val):
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ('true', '1', 't', 'yes', 'y'):
        return True
    if s in ('false', '0', 'f', 'no', 'n'):
        return False
    return True

DEBUG = config('DEBUG', default=True, cast=_cast_bool)

ALLOWED_HOSTS = config('ALLOWED_HOSTS', 
                       default='inruta-gcbcfkfhcsauh5d7.centralus-01.azurewebsites.net,localhost,127.0.0.1', 
                       cast=Csv())


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'usuarios',
    'corsheaders', 
    'storages',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',  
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

# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': config('DB_NAME'),
        'USER': config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST': config('DB_HOST'),
        'PORT': config('DB_PORT'),
        'OPTIONS': {
            'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            'ssl': {'ca': config('MYSQL_SSL_CA', default=None, cast=lambda x: x if x != 'None' else None)}
        }
    }
}

# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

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

# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'es-cl'

TIME_ZONE = 'America/Santiago'

USE_I18N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

# Configuración para Azure Storage para archivos estáticos
if not DEBUG:  # Solo en producción
    DEFAULT_FILE_STORAGE = 'storages.backends.azure_storage.AzureStorage'
    STATICFILES_STORAGE = 'storages.backends.azure_storage.AzureStorage'
    
    AZURE_ACCOUNT_NAME = config('AZURE_ACCOUNT_NAME')
    AZURE_ACCOUNT_KEY = config('AZURE_ACCOUNT_KEY')
    AZURE_CONTAINER = 'static'
    AZURE_CUSTOM_DOMAIN = f'{AZURE_ACCOUNT_NAME}.blob.core.windows.net'
    
    # URL de archivos estáticos
    STATIC_URL = f'https://{AZURE_CUSTOM_DOMAIN}/{AZURE_CONTAINER}/'
else:
    # Configuración local
    STATIC_URL = '/static/'
    STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
    STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]

# Para servir archivos multimedia
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Authentication settings
AUTH_USER_MODEL = 'usuarios.Usuario' # Modelo de usuario personalizado
LOGIN_URL = 'VistaInicioDeSesion'  # URL a la que se redirige si el usuario no está autenticado

# Correo transaccional mediante django-anymail y Brevo.
EMAIL_BACKEND = config(
    'EMAIL_BACKEND',
    default='anymail.backends.brevo.EmailBackend'
)
DEFAULT_FROM_EMAIL = config('CORREO_REMITENTE', default='no-reply@inruta.cl')
ANYMAIL = {
    'BREVO_API_KEY': config('CLAVE_API_BREVO', default=''),
}
TIEMPO_TOKEN_ACTIVACION_MINUTOS = config(
    'TIEMPO_TOKEN_ACTIVACION_MINUTOS', default=24 * 60, cast=int
)
TIEMPO_TOKEN_RECUPERACION_MINUTOS = config(
    'TIEMPO_TOKEN_RECUPERACION_MINUTOS', default=60, cast=int
)

# Configuración de CORS
CORS_ALLOW_ALL_ORIGINS = True

# Lista de dominios confiables para CSRF
CSRF_TRUSTED_ORIGINS = [
    'https://inruta-gcbcfkfhcsauh5d7.centralus-01.azurewebsites.net',
    'http://inruta-gcbcfkfhcsauh5d7.centralus-01.azurewebsites.net'
]

# Configuración de CORS si es necesario
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

# Para desarrollo
if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = True

# Log informativo que no termine la aplicación
if not os.path.exists(os.path.join(BASE_DIR, 'staticfiles')):
    print("¡Advertencia! El directorio 'staticfiles' no existe.")
    print("Directorios disponibles:", os.listdir(BASE_DIR))
    if os.path.exists(os.path.join(BASE_DIR, 'static')):
        print("Se encontró el directorio 'static'.")
    else:
        print("No se pudo encontrar un directorio de archivos estáticos.")
        os.makedirs(os.path.join(BASE_DIR, 'staticfiles'), exist_ok=True)
