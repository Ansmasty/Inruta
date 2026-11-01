from django.urls import path
from . import views

urlpatterns = [
    # Cuentas y navegacion principal
    path('', views.vista_inicio_sesion, name='iniciar_sesion'),
    path('registro/', views.registro, name='registro'),
    path('iniciar-sesion/', views.iniciar_sesion, name='login'),
    path(
        'registrar-usuario/',
        views.registrar_usuario,
        name='registrar_usuario',
    ),
    path(
        'activar-cuenta/<str:token>/',
        views.activar_cuenta,
        name='activar_cuenta',
    ),
    path(
        'solicitar-recuperacion/',
        views.solicitar_recuperacion,
        name='solicitar_recuperacion',
    ),
    path(
        'restablecer-contrasena/<str:token>/',
        views.restablecer_contrasena,
        name='restablecer_contrasena',
    ),
    path(
        'perfil-conductor/',
        views.perfil_usuario_conductor,
        name='perfil_conductor',
    ),
    path(
        'perfil-pasajero/',
        views.perfil_usuario_pasajero,
        name='perfil_pasajero',
    ),
    path(
        'editar-conductor/',
        views.editar_usuario_conductor,
        name='editar_conductor',
    ),
    path(
        'editar-pasajero/',
        views.editar_usuario_pasajero,
        name='editar_pasajero',
    ),
    path(
        'cambiar-contrasena/',
        views.cambiar_contrasena,
        name='cambiar_contrasena',
    ),
    path('eliminar-cuenta/', views.eliminar_cuenta, name='eliminar_cuenta'),
    path('cerrar-sesion/', views.cerrar_sesion, name='cerrar_sesion'),

    # Viajes y destinos
    path('inicio-conductor/', views.inicio_conductor, name='inicio_conductor'),
    path('inicio-pasajero/', views.inicio_pasajero, name='inicio_pasajero'),
    path(
        'destinos-conductor/',
        views.vista_destinos,
        name='destinos_conductor',
    ),
    path('historial-viajes/', views.historial_viajes, name='historial_viajes'),
    path('registrar-viaje/', views.registrar_viaje, name='registrar_viaje'),
    path(
        'modificar-viaje/<int:viaje_id>/',
        views.modificar_viaje,
        name='modificar_viaje',
    ),
    path(
        'eliminar-viaje/<int:viaje_id>/',
        views.eliminar_viaje,
        name='eliminar_viaje',
    ),
    path(
        'reservar-viaje/<int:viaje_id>/',
        views.reservar_viaje,
        name='reservar_viaje',
    ),
    path(
        'cancelar-reserva/<int:viaje_id>/',
        views.cancelar_reserva,
        name='cancelar_reserva',
    ),
    path(
        'viaje/<int:viaje_id>/activo/',
        views.vista_viaje_activo_conductor,
        name='viaje_activo_conductor',
    ),
    path(
        'viaje/<int:viaje_id>/seguimiento/',
        views.vista_seguimiento_pasajero,
        name='seguimiento_pasajero',
    ),

    # Ciclo de vida de viajes
    path(
        'viaje/<int:viaje_id>/iniciar/',
        views.accion_iniciar_viaje,
        name='iniciar_viaje',
    ),
    path(
        'viaje/<int:viaje_id>/partir/',
        views.accion_partir_viaje,
        name='partir_viaje',
    ),
    path(
        'viaje/<int:viaje_id>/terminar/',
        views.accion_terminar_viaje,
        name='terminar_viaje',
    ),
    path(
        'viaje/<int:viaje_id>/descenso/<int:pasajero_id>/',
        views.accion_marcar_descenso,
        name='marcar_descenso',
    ),
    path(
        'viaje/<int:viaje_id>/confirmar-llegada/',
        views.accion_confirmar_llegada,
        name='confirmar_llegada',
    ),
    path(
        'viaje/<int:viaje_id>/solicitud/<int:pasajero_id>/aceptar/',
        views.accion_aceptar_reserva,
        name='aceptar_reserva',
    ),
    path(
        'viaje/<int:viaje_id>/solicitud/<int:pasajero_id>/rechazar/',
        views.accion_rechazar_reserva,
        name='rechazar_reserva',
    ),

    # Alertas
    path('alertas/', views.ver_alertas, name='ver_alertas'),
    path(
        'alertas/contar/',
        views.contar_alertas_no_leidas,
        name='contar_alertas_no_leidas',
    ),

    # Administracion
    path(
        'administracion/iniciar-sesion/',
        views.administracion_iniciar_sesion,
        name='administracion_iniciar_sesion',
    ),
    path(
        'administracion/cerrar-sesion/',
        views.administracion_cerrar_sesion,
        name='administracion_cerrar_sesion',
    ),
    path(
        'administracion/panel/',
        views.administracion_panel,
        name='administracion_panel',
    ),
    path(
        'administracion/reportes/previsualizar/',
        views.administracion_previsualizar_reporte,
        name='administracion_previsualizar_reporte',
    ),
    path(
        'administracion/reportes/exportar/',
        views.administracion_exportar_reporte,
        name='administracion_exportar_reporte',
    ),
    path(
        'administracion/reportes/historial/',
        views.administracion_historial_exportaciones,
        name='administracion_historial_exportaciones',
    ),
    path(
        'administracion/ranking/',
        views.administracion_ranking,
        name='administracion_ranking',
    ),
    path(
        'administracion/ranking/recompensas/asignar/',
        views.administracion_asignar_recompensa,
        name='administracion_asignar_recompensa',
    ),

    # Pagina de error 404 personalizada (siempre al final)
    path(
        '<path:ruta_inexistente>',
        views.pagina_no_encontrada,
        name='pagina_no_encontrada',
    ),
]
