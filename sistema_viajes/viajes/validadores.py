from __future__ import annotations

from datetime import date, datetime, time
import re

from django.core.exceptions import ValidationError
from django.utils import timezone

PATRON_HORA_VIAJE = re.compile(r'^\d{2}:\d{2}(:\d{2})?$')


def validar_cupos(valor: int) -> None:
    """Valida que los cupos iniciales de un viaje esten entre 0 y 8.
    El 0 para que aparezca no disponible
    """
    if valor < 0 or valor > 8:
        raise ValidationError('El número de cupos debe estar entre 0 y 8.')


def validar_fecha_viaje(valor: date | None) -> None:
    """Valida que la fecha de viaje no sea en el pasado."""
    if valor and valor < timezone.localdate():
        raise ValidationError('La fecha de viaje no puede ser en el pasado.')


def validar_hora_viaje(texto: str | None) -> time:
    """Valida y convierte un texto con formato 'HH:MM' o 'HH:MM:SS' a time.

    Lanza ValidationError si el texto es nulo, no es cadena o no cumple
    con ninguno de los formatos admitidos.
    """
    if not texto or not isinstance(texto, str):
        raise ValidationError('La hora del viaje no es válida.')

    texto_limpio = texto.strip()
    if not PATRON_HORA_VIAJE.match(texto_limpio):
        raise ValidationError('La hora del viaje no es válida.')

    for formato in ('%H:%M', '%H:%M:%S'):
        try:
            return datetime.strptime(texto_limpio, formato).time()
        except ValueError:
            continue
    raise ValidationError('La hora del viaje no es válida.')


def validar_transicion_estado(
    estado_actual: str, estado_nuevo: str
) -> bool:
    """Valida que la transicion respete la maquina de estados de viaje."""
    if estado_actual == estado_nuevo:
        return True
    transiciones_permitidas = {
        'programado': {'iniciado', 'cancelado', 'no_realizado'},
        'iniciado': {'en_viaje', 'cancelado'},
        'en_viaje': {'terminado', 'cancelado'},
        'terminado': set(),
        'cancelado': set(),
        'no_realizado': set(),
    }
    destinos_permitidos = transiciones_permitidas.get(estado_actual, set())
    if estado_nuevo not in destinos_permitidos:
        raise ValidationError(
            f'No se puede cambiar el estado de "{estado_actual}" a '
            f'"{estado_nuevo}".'
        )
    return True


def calcular_penalizacion_cancelacion(estado_actual: str) -> bool:
    """Calcula si una cancelacion aplica penalizacion segun el estado."""
    return estado_actual in ['iniciado', 'en_viaje']
