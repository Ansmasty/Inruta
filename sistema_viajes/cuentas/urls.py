"""Rutas de autenticacion, registro y perfil de la app cuentas."""
from django.urls import path

from . import vistas

urlpatterns = [
    path('', vistas.vista_inicio_sesion, name='iniciar_sesion'),
    path('registro/', vistas.registro, name='registro'),
    path('iniciar-sesion/', vistas.iniciar_sesion, name='login'),
    path(
        'registrar-usuario/',
        vistas.registrar_usuario,
        name='registrar_usuario',
    ),
    path(
        'activar-cuenta/<str:token>/',
        vistas.activar_cuenta,
        name='activar_cuenta',
    ),
    path(
        'solicitar-recuperacion/',
        vistas.solicitar_recuperacion,
        name='solicitar_recuperacion',
    ),
    path(
        'restablecer-contrasena/<str:token>/',
        vistas.restablecer_contrasena,
        name='restablecer_contrasena',
    ),
    path(
        'perfil-conductor/',
        vistas.perfil_usuario_conductor,
        name='perfil_conductor',
    ),
    path(
        'perfil-pasajero/',
        vistas.perfil_usuario_pasajero,
        name='perfil_pasajero',
    ),
    path(
        'editar-conductor/',
        vistas.editar_usuario_conductor,
        name='editar_conductor',
    ),
    path(
        'editar-pasajero/',
        vistas.editar_usuario_pasajero,
        name='editar_pasajero',
    ),
    path(
        'cambiar-contrasena/',
        vistas.cambiar_contrasena,
        name='cambiar_contrasena',
    ),
    path('eliminar-cuenta/', vistas.eliminar_cuenta, name='eliminar_cuenta'),
    path('cerrar-sesion/', vistas.cerrar_sesion, name='cerrar_sesion'),
]
