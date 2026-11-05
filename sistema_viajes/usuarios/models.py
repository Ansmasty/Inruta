"""Fachada de compatibilidad para modelos del sistema."""
from administracion.models import DefinicionMetrica, HistorialExportacion
from alertas.models import Alerta
from cuentas.models import Carrera, Sede, TokenUsuario, Usuario
from reputacion.models import (
    EvaluacionUsuario,
    OtorgamientoRecompensa,
    Recompensa,
)
from trazabilidad.models import RegistroEventoViaje
from viajes.models import (
    HistorialCancelacionViaje,
    ReservaViaje,
    TrayectoGeografico,
    Viaje,
)

__all__ = [
    'Alerta',
    'Carrera',
    'DefinicionMetrica',
    'EvaluacionUsuario',
    'HistorialCancelacionViaje',
    'HistorialExportacion',
    'OtorgamientoRecompensa',
    'Recompensa',
    'RegistroEventoViaje',
    'ReservaViaje',
    'Sede',
    'TokenUsuario',
    'TrayectoGeografico',
    'Usuario',
    'Viaje',
]
