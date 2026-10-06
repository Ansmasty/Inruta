import logging
from . models import RegistroEventoViaje

registrador = logging.getLogger(__name__)

def registrar_evento_viaje(viaje, tipo_evento, actor=None, afectado=None, **detalles):
    try:
        return RegistroEventoViaje.objects.create(
            viaje=viaje,
            usuario_actor=actor,
            usuario_afectado=afectado,
            tipo_evento=tipo_evento,
            detalles=detalles,
        )
    except Exception:
        registrador.exceptiion('No se pudo registrar el evento %s', tipo_evento)
        return None
