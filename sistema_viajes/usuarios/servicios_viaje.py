"""Fachada de compatibilidad para servicios de viaje y reservas."""
import logging

from alertas.servicios import generar_hash_alerta
from viajes.servicios import (
    _calcular_tiempo_anticipacion_minutos,
    _enlace_seguimiento_pasajero,
    _enlace_viaje_activo_conductor,
    _notificar_pasajeros_viaje,
    _obtener_pasajeros_afectados_cancelacion,
    _obtener_pasajeros_reservados,
    _obtener_reserva_bloqueada,
    _obtener_viaje_bloqueado,
    _obtener_viaje_bloqueado_conductor,
    aceptar_solicitud_reserva,
    cancelar_reserva_pasajero,
    cancelar_viaje_conductor,
    confirmar_llegada_pasajero,
    enviar_alerta_focalizada,
    iniciar_viaje,
    marcar_pasajero_descendido,
    partir_en_viaje,
    rechazar_solicitud_reserva,
    reservar_cupo,
    terminar_viaje,
)

registrador = logging.getLogger('usuarios.servicios_viaje')

__all__ = [
    '_calcular_tiempo_anticipacion_minutos',
    '_enlace_seguimiento_pasajero',
    '_enlace_viaje_activo_conductor',
    '_notificar_pasajeros_viaje',
    '_obtener_pasajeros_afectados_cancelacion',
    '_obtener_pasajeros_reservados',
    '_obtener_reserva_bloqueada',
    '_obtener_viaje_bloqueado',
    '_obtener_viaje_bloqueado_conductor',
    'aceptar_solicitud_reserva',
    'cancelar_reserva_pasajero',
    'cancelar_viaje_conductor',
    'confirmar_llegada_pasajero',
    'enviar_alerta_focalizada',
    'generar_hash_alerta',
    'iniciar_viaje',
    'marcar_pasajero_descendido',
    'partir_en_viaje',
    'rechazar_solicitud_reserva',
    'registrador',
    'reservar_cupo',
    'terminar_viaje',
]
