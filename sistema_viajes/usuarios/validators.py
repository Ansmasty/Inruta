"""Fachada de compatibilidad para validadores del sistema."""
from cuentas.validadores import validar_nombre_completo
from viajes.validadores import (
    PATRON_HORA_VIAJE,
    calcular_penalizacion_cancelacion,
    validar_cupos,
    validar_fecha_viaje,
    validar_hora_viaje,
    validar_transicion_estado,
)

__all__ = [
    'PATRON_HORA_VIAJE',
    'calcular_penalizacion_cancelacion',
    'validar_cupos',
    'validar_fecha_viaje',
    'validar_hora_viaje',
    'validar_nombre_completo',
    'validar_transicion_estado',
]
