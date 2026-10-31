"""Fachada de compatibilidad para acciones de viaje."""
from viajes.acciones import (
    ResultadoAccionViaje,
    ejecutar_accion_viaje,
    responder_error_accion_viaje,
)

__all__ = [
    'ResultadoAccionViaje',
    'ejecutar_accion_viaje',
    'responder_error_accion_viaje',
]
