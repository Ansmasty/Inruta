"""Módulo de compatibilidad retrocompatible para filtros de eventos."""
from administracion.filtros_eventos import (
    aplicar_filtros_eventos,
    aplicar_filtros_sede_y_fecha,
)

__all__ = [
    'aplicar_filtros_eventos',
    'aplicar_filtros_sede_y_fecha',
]
