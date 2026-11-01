from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.db import transaction

from .models import RegistroEventoViaje

if TYPE_CHECKING:
    from cuentas.models import Usuario
    from viajes.models import Viaje

registrador = logging.getLogger('usuarios.trazabilidad')


def registrar_evento_viaje(
    viaje: Viaje | None,
    tipo_evento: str,
    actor: Usuario | None = None,
    afectado: Usuario | None = None,
    **detalles: Any,
) -> RegistroEventoViaje | None:
    """Registra un evento de auditoria del ciclo de vida de un viaje.

    Aplica politica de mejor esfuerzo: la creacion del evento se ejecuta
    en un savepoint y cualquier excepcion se absorbe y registra en el log,
    retornando None para garantizar que la operacion de negocio principal
    nunca se interrumpa ni rompa la transaccion exterior.
    """
    try:
        with transaction.atomic():
            return RegistroEventoViaje.objects.create(
                viaje=viaje,
                usuario_actor=actor,
                usuario_afectado=afectado,
                tipo_evento=tipo_evento,
                detalles=detalles,
            )
    except Exception:
        registrador.exception(
            'No se pudo registrar el evento %s', tipo_evento
        )
        return None
