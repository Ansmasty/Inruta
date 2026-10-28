from datetime import datetime, timedelta, time
from django.utils import timezone
from django.core.exceptions import ValidationError

#Función que valida los cupos
def validar_cupos(value):
    if value < 1 or value > 8:
        raise ValidationError('El número de cupos debe estar entre 1 y 8.')

#Funcion que valida la fecha de viaje para que no sea en el pasado
def validar_fecha_viaje(value):
    from django.utils import timezone
    if value and value < timezone.localdate():
        raise ValidationError('La fecha de viaje no puede ser en el pasado.')

#Funcion que valida la ventana de salida flexible (desde/hasta), soportanando cruce de medianoche
def validar_rango_horario(salida_desde, salida_hasta, max_diferencia_minutos=120):
    if not salida_desde:
        return
    # Franja operativa institucional: [ajustar según se nos informe] de momento queda como 06:00 a 23:59
    hora_minima = time(6, 0)
    if salida_desde < hora_minima:
        raise ValidationError('Los viajes no pueden programarse antes de las 06:00.')
    if not salida_hasta:
        return
    # Cálculo de duración de la ventana (soporta cruce de medianoche)
    ref_fecha = timezone.localdate()
    dt_desde = datetime.combine(ref_fecha, salida_desde)
    dt_hasta = datetime.combine(ref_fecha, salida_hasta)
    # Si salida_hasta es menor que salida_desde, cruzó la medianoche al día siguiente
    if salida_hasta < salida_desde:
        dt_hasta += timedelta(days=1)
    diferencia = (dt_hasta - dt_desde).total_seconds() / 60
    if diferencia < 0:
        raise ValidationError('El horario de salida máxima no puede ser anterior a la mínima.')
    if diferencia > max_diferencia_minutos:
        raise ValidationError(
            f'El rango de flexibilidad de salida no puede superar los {max_diferencia_minutos} minutos.'
        )

#Funcion que valida la transición respete la máquina de estados
def validar_transicion_estado(estado_actual, estado_nuevo):
        #Idempotencia: si ya está en el estado solicitad, no es error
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
                f'No se puede cambiar el estado de "{estado_actual}" a "{estado_nuevo}".'
            )
        return True


#Función que calcula si una cancelación aplica penalización
def calcular_penalizacion_cancelacion(estado_actual):
    #Se penaliza si el viaje ya estaba en estado "iniciado" o "en_viaje"
    return estado_actual in ['iniciado', 'en_viaje']


# Funcion que valida el nombre completo para evitar XSS e inyecciones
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

