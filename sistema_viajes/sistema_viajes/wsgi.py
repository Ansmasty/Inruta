"""Configuracion WSGI para el proyecto sistema_viajes.

Expone el objeto invocable WSGI como variable de modulo ``application``.
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE', 'sistema_viajes.settings.produccion'
)

application = get_wsgi_application()
