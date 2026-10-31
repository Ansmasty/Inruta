from datetime import date, datetime, time, timedelta
import re
from django.core.exceptions import ValidationError
from django.utils import timezone

PATRON_HORA_VIAJE = re.compile(r'^\d{2}:\d{2}(:\d{2})?$')


def validar_cupos(valor: int) -> None:
    """Valida que los cupos iniciales de un viaje esten entre 1 y 8."""
    if valor < 1 or valor > 8:
        raise ValidationError('El número de cupos debe estar entre 1 y 8.')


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


def validar_rango_horario(
    salida_desde: time | None,
    salida_hasta: time | None,
    max_diferencia_minutos: int = 120,
) -> None:
    """Valida la ventana de salida flexible (desde/hasta)."""
    if not salida_desde:
        return
    hora_minima = time(6, 0)
    if salida_desde < hora_minima:
        raise ValidationError(
            'Los viajes no pueden programarse antes de las 06:00.'
        )
    if not salida_hasta:
        return
    ref_fecha = timezone.localdate()
    dt_desde = datetime.combine(ref_fecha, salida_desde)
    dt_hasta = datetime.combine(ref_fecha, salida_hasta)
    if salida_hasta < salida_desde:
        dt_hasta += timedelta(days=1)
    diferencia = (dt_hasta - dt_desde).total_seconds() / 60
    if diferencia < 0:
        raise ValidationError(
            'El horario de salida máxima no puede ser anterior a la mínima.'
        )
    if diferencia > max_diferencia_minutos:
        raise ValidationError(
            'El rango de flexibilidad de salida no puede superar los '
            f'{max_diferencia_minutos} minutos.'
        )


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


def validar_nombre_completo(valor: str) -> None:
    """Valida que el nombre completo contenga solo caracteres seguros.

    Lanza ValidationError si el valor tras strip() esta vacio, supera los 100
    caracteres o contiene caracteres distintos de letras Unicode, espacios,
    apostrofo, guion y punto.
    """
    if not isinstance(valor, str):
        raise ValidationError(
            'El nombre completo debe ser una cadena de texto.'
        )

    nombre_limpio = valor.strip()
    if not nombre_limpio:
        raise ValidationError('El nombre completo no puede estar vacío.')

    if len(nombre_limpio) > 100:
        raise ValidationError(
            'El nombre completo no puede superar los 100 caracteres.'
        )

    caracteres_permitidos = {' ', "'", '-', '.'}
    if not all(
        c.isalpha() or c in caracteres_permitidos for c in nombre_limpio
    ):
        raise ValidationError(
            'El nombre completo contiene caracteres no permitidos.'
        )
