"""Rutas de consulta y conteo de alertas de la app alertas."""
from django.urls import path

from . import vistas

urlpatterns = [
    path('alertas/', vistas.ver_alertas, name='ver_alertas'),
    path(
        'alertas/contar/',
        vistas.contar_alertas_no_leidas,
        name='contar_alertas_no_leidas',
    ),
]
