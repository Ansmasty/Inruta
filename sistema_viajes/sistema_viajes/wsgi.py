"""
WSGI config for sistema_viajes project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.1/howto/deployment/wsgi/
"""

import os
from django.core.wsgi import get_wsgi_application
from django.contrib.staticfiles.handlers import StaticFilesHandler

os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE', 'sistema_viajes.settings.produccion'
)

# Aplicar el manejador de archivos estáticos si no se delega enteramente al storage CDN
is_production = os.environ.get('AZURE_DEPLOYMENT', 'false').lower() == 'true'
if is_production:
    application = StaticFilesHandler(get_wsgi_application())
else:
    application = get_wsgi_application()
