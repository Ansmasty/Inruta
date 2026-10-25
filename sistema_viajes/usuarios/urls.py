from django.urls import path
from . import views

urlpatterns = [
    # Templates
    path('registro/', views.registro, name='registro'),
    path('homeConductor/', views.homeConductor, name='homeConductor'),
    path('perfilUsuarioConductor/', views.perfil_usuario_conductor, name='perfilUsuarioConductor'),
    path('perfilUsuarioPasajero/', views.perfil_usuario_pasajero, name='perfilUsuarioPasajero'),
    path('homePasajero/', views.homePasajero, name='homePasajero'),
    path('', views.vista_login, name='VistaInicioDeSesion'),
    path('destinoConductor/', views.vista_destinos, name='destinoConductor'),
    path('InicioDeSesion/', views.InicioDeSesion, name='InicioDeSesion'),
    path('activar-cuenta/<str:token>/', views.activar_cuenta, name='activar_cuenta'),
    path('solicitar-recuperacion/', views.solicitar_recuperacion, name='solicitar_recuperacion'),
    path('restablecer-contrasena/<str:token>/', views.RestablecerContraseña, name='restablecer_contrasena'),
    path('viaje/<int:viaje_id>/activo/', views.vista_viaje_activo_conductor, name='viaje_activo_conductor'),
    path('viaje/<int:viaje_id>/seguimiento/', views.vista_seguimiento_pasajero, name='seguimiento_pasajero'),

    # Administración
    path('administracion/login/', views.admin_login, name='admin_login'),
    path('administracion/logout/', views.admin_logout, name='admin_logout'),
    path('administracion/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('administracion/reportes/preview/', views.admin_report_preview, name='admin_report_preview'),
    path('administracion/reportes/exportar/', views.admin_report_export, name='admin_report_export'),
    path('administracion/reportes/historial/', views.admin_export_history, name='admin_export_history'),
    path('administracion/ranking/', views.admin_ranking, name='admin_ranking'),
    path('administracion/ranking/recompensas/asignar/', views.admin_assign_reward, name='admin_assign_reward'),

    # Funciones
    path('login/', views.InicioDeSesion, name='login'),
    path('RegistrarUsuario/', views.RegistrarUsuario, name='RegistrarUsuario'),
    path('historial-viajes/', views.historial_viajes, name='historial_viajes'),
    path('registrarViaje/', views.RegistrarViaje, name='RegistrarViaje'),
    path('activar_viaje/<int:viaje_id>/', views.activar_viaje, name='activar_viaje'),
    path('reservar_viaje/<int:viaje_id>/', views.reservar_viaje, name='reservar_viaje'),
    path('cancelar_reserva/<int:viaje_id>/', views.cancelar_reserva, name='cancelar_reserva'),
    path('editar_usuario_conductor/', views.editar_usuario_conductor, name='editar_usuario_conductor'),
    path('CambiarContraseña/', views.CambiarContraseña, name='CambiarContraseña'),
    path('editar_usuario_pasajero/', views.editar_usuario_pasajero, name='editar_usuario_pasajero'),
    path('EliminarCuenta/', views.EliminarCuenta, name='EliminarCuenta'),
    path('CerrarSesion/', views.CerrarSesion, name='CerrarSesion'),
    path('eliminar_viaje/<int:viaje_id>/', views.eliminar_viaje, name='eliminar_viaje'),
    path('modificar_viaje/<int:viaje_id>/', views.modificar_viaje, name='modificar_viaje'),
    path('alertas/', views.ver_alertas, name='ver_alertas'),
    path('alertas/contar/', views.contar_alertas_no_leidas, name='contar_alertas_no_leidas'),
     # Ciclo de vida y seguimiento de viajes
    path('viaje/<int:viaje_id>/iniciar/', views.iniciar_viaje_view, name='iniciar_viaje'),
    path('viaje/<int:viaje_id>/partir/', views.partir_viaje_view, name='partir_viaje'),
    path('viaje/<int:viaje_id>/terminar/', views.terminar_viaje_view, name='terminar_viaje'),
    path('viaje/<int:viaje_id>/descenso/<int:pasajero_id>/', views.marcar_descenso_view, name='marcar_descenso'),
    path('viaje/<int:viaje_id>/confirmar-llegada/', views.confirmar_llegada_view, name='confirmar_llegada'),
    path('viaje/<int:viaje_id>/solicitud/<int:pasajero_id>/aceptar/', views.aceptar_reserva_view, name='aceptar_reserva'),
    path('viaje/<int:viaje_id>/solicitud/<int:pasajero_id>/rechazar/', views.rechazar_reserva_view, name='rechazar_reserva'),
    
    
    # Página de error 404 personalizada siempre debería ir al final de las rutas para capturar cualquier ruta no definida
    path('<path:ruta_inexistente>', views.pagina_no_encontrada, name='pagina_no_encontrada'),
]