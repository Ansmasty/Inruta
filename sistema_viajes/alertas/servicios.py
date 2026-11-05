from __future__ import annotations

from datetime import datetime
import hashlib
import logging
from typing import TYPE_CHECKING

from django.utils import timezone

from nucleo.constantes import PRIORIDAD_ALERTA_MEDIA
from .models import Alerta

if TYPE_CHECKING:
    from cuentas.models import Usuario
    from viajes.models import Viaje

registrador = logging.getLogger('usuarios.servicios_viaje')


def generar_hash_alerta(
    usuario_id: int,
    tipo: str,
    viaje_id: int | None = None,
    momento: datetime | None = None,
) -> str:
    """Genera un hash unico SHA-256 para evitar duplicar alertas."""
    ahora = momento or timezone.now()
    marca_tiempo_5min = ahora.strftime('%Y%m%d%H') + str(ahora.minute // 5)
    cadena_base = (
        f"{usuario_id}:{tipo}:"
        f"{'none' if tipo == 'nuevo_viaje' else (viaje_id or 'none')}:"
        f"{marca_tiempo_5min}"
    )
    return hashlib.sha256(cadena_base.encode('utf-8')).hexdigest()


def enviar_alerta_focalizada(
    usuario: Usuario,
    titulo: str,
    mensaje: str,
    tipo: str,
    viaje: Viaje | None = None,
    prioridad: str = PRIORIDAD_ALERTA_MEDIA,
    enlace_accion: str = '',
    momento: datetime | None = None,
) -> Alerta | None:
    """Crea una alerta para un usuario especifico verificando deduplicacion."""
    hash_dedup = generar_hash_alerta(
        usuario.id,
        tipo,
        viaje.id if viaje else None,
        momento=momento,
    )

    if Alerta.objects.filter(
        usuario=usuario, hash_deduplicacion=hash_dedup
    ).exists():
        registrador.info(
            'Alerta duplicada omitida para usuario %s con hash %s',
            usuario.id,
            hash_dedup,
        )
        return None

    return Alerta.objects.create(
        usuario=usuario,
        titulo=titulo,
        mensaje=mensaje,
        tipo=tipo,
        viaje=viaje,
        prioridad=prioridad,
        enlace_accion=enlace_accion,
        hash_deduplicacion=hash_dedup,
    )


def _notificar_pasajeros_viaje(
    viaje: Viaje,
    pasajeros: list[Usuario],
    titulo: str,
    mensaje: str,
    tipo: str,
    prioridad: str,
    enlace_accion: str = '',
) -> None:
    """Notifica en lote a los pasajeros en 2 consultas constantes (D1)."""
    if not pasajeros:
        return None

    ahora = timezone.now()
    pasajeros_unicos: list[tuple[Usuario, str]] = []
    vistos: set[tuple[int, str]] = set()

    for pasajero in pasajeros:
        hash_dedup = generar_hash_alerta(
            pasajero.id,
            tipo,
            viaje.id if viaje else None,
            momento=ahora,
        )
        clave = (pasajero.id, hash_dedup)
        if clave not in vistos:
            vistos.add(clave)
            pasajeros_unicos.append((pasajero, hash_dedup))

    ids_usuarios = [p[0].id for p in pasajeros_unicos]
    hashes = [p[1] for p in pasajeros_unicos]

    existentes = set(
        Alerta.objects.filter(
            usuario_id__in=ids_usuarios,
            hash_deduplicacion__in=hashes,
        ).values_list('usuario_id', 'hash_deduplicacion')
    )

    nuevas_alertas: list[Alerta] = []
    for pasajero, hash_dedup in pasajeros_unicos:
        if (pasajero.id, hash_dedup) in existentes:
            registrador.info(
                'Alerta duplicada omitida para usuario %s con hash %s',
                pasajero.id,
                hash_dedup,
            )
        else:
            nuevas_alertas.append(
                Alerta(
                    usuario=pasajero,
                    titulo=titulo,
                    mensaje=mensaje,
                    tipo=tipo,
                    viaje=viaje,
                    prioridad=prioridad,
                    enlace_accion=enlace_accion,
                    hash_deduplicacion=hash_dedup,
                )
            )

    if nuevas_alertas:
        Alerta.objects.bulk_create(nuevas_alertas, batch_size=500)
