"""Reexportacion de servicios y modelos de trazabilidad."""
from __future__ import annotations

from trazabilidad.models import RegistroEventoViaje
from trazabilidad.servicios import registrar_evento_viaje, registrador

__all__ = [
    'RegistroEventoViaje',
    'registrar_evento_viaje',
    'registrador',
]
