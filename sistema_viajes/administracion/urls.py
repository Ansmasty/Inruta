"""Rutas del panel administrativo de la app administracion."""
from django.urls import path

from . import vistas

urlpatterns = [
    path(
        'administracion/iniciar-sesion/',
        vistas.administracion_iniciar_sesion,
        name='administracion_iniciar_sesion',
    ),
    path(
        'administracion/cerrar-sesion/',
        vistas.administracion_cerrar_sesion,
        name='administracion_cerrar_sesion',
    ),
    path(
        'administracion/panel/',
        vistas.administracion_panel,
        name='administracion_panel',
    ),
    path(
        'administracion/reportes/previsualizar/',
        vistas.administracion_previsualizar_reporte,
        name='administracion_previsualizar_reporte',
    ),
    path(
        'administracion/reportes/exportar/',
        vistas.administracion_exportar_reporte,
        name='administracion_exportar_reporte',
    ),
    path(
        'administracion/reportes/historial/',
        vistas.administracion_historial_exportaciones,
        name='administracion_historial_exportaciones',
    ),
    path(
        'administracion/ranking/',
        vistas.administracion_ranking,
        name='administracion_ranking',
    ),
    path(
        'administracion/ranking/recompensas/asignar/',
        vistas.administracion_asignar_recompensa,
        name='administracion_asignar_recompensa',
    ),
]
