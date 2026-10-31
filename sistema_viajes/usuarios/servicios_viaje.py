from __future__ import annotations

from datetime import datetime
import hashlib
import logging
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .constantes import (
    MENSAJE_VIAJE_NO_EXISTE,
    PRIORIDAD_ALERTA_ALTA,
    PRIORIDAD_ALERTA_MEDIA,
)
from .models import (
    Alerta,
    HistorialCancelacionViaje,
    RegistroEventoViaje,
    ReservaViaje,
    Usuario,
    Viaje,
)
from .trazabilidad import registrar_evento_viaje
from .validators import (
    calcular_penalizacion_cancelacion,
    validar_transicion_estado,
)

registrador = logging.getLogger(__name__)


# ============================================================================
# BLOQUE 1: DESPACHO Y DEDUPLICACION DE ALERTAS FOCALIZADAS
# ============================================================================


def _enlace_seguimiento_pasajero(viaje_id: int) -> str:
    """Construye la URL de seguimiento del viaje para el pasajero."""
    return reverse('seguimiento_pasajero', args=[viaje_id])


def _enlace_viaje_activo_conductor(viaje_id: int) -> str:
    """Construye la URL de gestion del viaje activo para el conductor."""
    return reverse('viaje_activo_conductor', args=[viaje_id])


def generar_hash_alerta(
    usuario_id: int,
    tipo: str,
    viaje_id: int | None,
    momento: datetime | None = None,
) -> str:
    """Genera un hash unico SHA-256 para evitar duplicar alertas.

    Permite inyectar un momento pre-calculado para operaciones en lote (D3).
    """
    ahora = momento or timezone.now()
    marca_tiempo_5min = ahora.strftime('%Y%m%d%H') + str(ahora.minute // 5)
    cadena_base = (
        f"{usuario_id}:{tipo}:{viaje_id or 'none'}:{marca_tiempo_5min}"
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


def _obtener_pasajeros_reservados(viaje: Viaje) -> list[Usuario]:
    """Obtiene los usuarios pasajeros con reserva confirmada o en transito."""
    reservas = viaje.reservas_detalle.filter(
        estado__in=[
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
            ReservaViaje.Estado.DESCENDIDO,
        ]
    ).select_related('pasajero')
    return [r.pasajero for r in reservas]


def _obtener_pasajeros_afectados_cancelacion(viaje: Viaje) -> list[Usuario]:
    """Obtiene usuarios con solicitudes pendientes o reservas activas."""
    reservas = viaje.reservas_detalle.filter(
        estado__in=[
            ReservaViaje.Estado.PENDIENTE,
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
        ]
    ).select_related('pasajero')
    return [r.pasajero for r in reservas]


def _obtener_viaje_bloqueado(viaje_id: int) -> Viaje:
    """Obtiene y bloquea el viaje por clave primaria o lanza error."""
    try:
        return Viaje.objects.select_for_update().get(pk=viaje_id)
    except Viaje.DoesNotExist:
        raise ValidationError(MENSAJE_VIAJE_NO_EXISTE)


def _obtener_viaje_bloqueado_conductor(
    viaje_id: int, conductor: Usuario, mensaje_permiso: str
) -> Viaje:
    """Bloquea el viaje y verifica que el usuario sea su conductor."""
    viaje = _obtener_viaje_bloqueado(viaje_id)
    if viaje.conductor_id != conductor.id:
        raise PermissionDenied(mensaje_permiso)
    return viaje


def _obtener_reserva_bloqueada(
    viaje: Viaje, mensaje_error: str, **criterios_filtro: Any
) -> ReservaViaje:
    """Obtiene y bloquea una reserva del viaje o lanza ValidationError."""
    reserva = (
        ReservaViaje.objects.select_for_update()
        .filter(viaje=viaje, **criterios_filtro)
        .first()
    )
    if not reserva:
        raise ValidationError(mensaje_error)
    return reserva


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


# ============================================================================
# BLOQUE 2: RESERVA CONCURRENTE CON BLOQUEO A NIVEL DE FILA
# ============================================================================


def reservar_cupo(
    viaje_id: int,
    pasajero: Usuario,
    punto_bajada: str | None = None,
) -> ReservaViaje:
    """Crea solicitud de reserva en PENDIENTE y retiene cupo atomicamente."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado(viaje_id)

        if viaje.estado != Viaje.ESTADO_PROGRAMADO:
            raise ValidationError(
                'Solo se pueden solicitar cupos en viajes programados.'
            )

        if viaje.conductor_id == pasajero.id:
            raise ValidationError(
                'No puedes reservar un cupo en tu propio viaje.'
            )

        estados_activos = [
            ReservaViaje.Estado.PENDIENTE,
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
        ]
        reserva_activa = (
            ReservaViaje.objects.select_for_update()
            .filter(viaje=viaje, pasajero=pasajero, estado__in=estados_activos)
            .first()
        )
        if reserva_activa:
            if reserva_activa.estado == ReservaViaje.Estado.PENDIENTE:
                raise ValidationError(
                    'Ya tienes una solicitud pendiente para este viaje. '
                    'Espera la confirmación del conductor.'
                )
            raise ValidationError(
                'Ya tienes un cupo confirmado en este viaje.'
            )

        if viaje.cupos <= 0:
            raise ValidationError(
                'No quedan cupos disponibles para este viaje.'
            )

        viaje.cupos -= 1
        viaje.save()

        reserva = ReservaViaje.objects.create(
            viaje=viaje,
            pasajero=pasajero,
            punto_bajada=punto_bajada or viaje.destino,
            estado=ReservaViaje.Estado.PENDIENTE,
        )

        registrar_evento_viaje(
            viaje,
            RegistroEventoViaje.EVENTO_RESERVA,
            actor=pasajero,
            afectado=pasajero,
            cupos_restantes=viaje.cupos,
            detalles={
                'estado': ReservaViaje.Estado.PENDIENTE,
                'punto_bajada': reserva.punto_bajada,
            },
        )

        enviar_alerta_focalizada(
            usuario=viaje.conductor,
            titulo='Nueva solicitud de reserva',
            mensaje=(
                f'{pasajero.nombre_completo} '
                f"({pasajero.carrera or 'Estudiante'}) ha solicitado "
                f'unirse a tu viaje a {viaje.destino}.'
            ),
            tipo='solicitud_reserva',
            viaje=viaje,
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion=_enlace_viaje_activo_conductor(viaje.id),
        )

        return reserva


def aceptar_solicitud_reserva(
    viaje_id: int, conductor: Usuario, pasajero_id: int
) -> ReservaViaje:
    """El conductor acepta la solicitud pasando la reserva a RESERVADO."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede aceptar solicitudes.',
        )
        if viaje.estado != Viaje.ESTADO_PROGRAMADO:
            raise ValidationError(
                'Solo se pueden gestionar solicitudes en viajes programados.'
            )
        reserva = _obtener_reserva_bloqueada(
            viaje,
            'No se encontró una solicitud pendiente para este pasajero.',
            pasajero_id=pasajero_id,
            estado=ReservaViaje.Estado.PENDIENTE,
        )

        reserva.estado = ReservaViaje.Estado.RESERVADO
        reserva.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_RESERVA,
            actor=conductor, afectado=reserva.pasajero,
            detalles={
                'accion': 'aceptada',
                'conductor': conductor.nombre_completo,
            },
        )

        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo='¡Solicitud aceptada!',
            mensaje=(
                f'{conductor.nombre_completo} ha aceptado tu solicitud '
                f'hacia {viaje.destino}. Ya puedes ver los datos de contacto.'
            ),
            tipo='reserva_aceptada',
            viaje=viaje,
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion=_enlace_seguimiento_pasajero(viaje.id),
        )

        return reserva


def rechazar_solicitud_reserva(
    viaje_id: int,
    conductor: Usuario,
    pasajero_id: int,
    motivo: str = 'Cupo no disponible',
) -> ReservaViaje:
    """El conductor rechaza la solicitud: pasa a RECHAZADO y devuelve cupo."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede rechazar solicitudes.',
        )
        if viaje.estado != Viaje.ESTADO_PROGRAMADO:
            raise ValidationError(
                'Solo se pueden gestionar solicitudes en viajes programados.'
            )
        reserva = _obtener_reserva_bloqueada(
            viaje,
            'No se encontró una solicitud pendiente para este pasajero.',
            pasajero_id=pasajero_id,
            estado=ReservaViaje.Estado.PENDIENTE,
        )

        reserva.estado = ReservaViaje.Estado.RECHAZADO
        reserva.save()

        viaje.cupos += 1
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            actor=conductor, afectado=reserva.pasajero,
            detalles={'accion': 'rechazada', 'motivo': motivo},
        )

        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo='Solicitud de viaje no aceptada',
            mensaje=(
                f'Tu solicitud para el viaje hacia {viaje.destino} '
                'no pudo ser aceptada por el conductor.'
            ),
            tipo='reserva_rechazada',
            viaje=viaje,
            prioridad=PRIORIDAD_ALERTA_MEDIA,
        )

        return reserva


# ============================================================================
# BLOQUE 3: CONTROL DE CICLO DE VIDA (IDEMPOTENTE Y EXCLUSIVO DEL CONDUCTOR)
# ============================================================================


def iniciar_viaje(viaje_id: int, conductor: Usuario) -> Viaje:
    """Transicion: programado -> iniciado. Idempotente."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede iniciarlo.',
        )
        if viaje.estado == Viaje.ESTADO_INICIADO:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_INICIADO)

        viaje.estado = Viaje.ESTADO_INICIADO
        viaje.iniciado_en = timezone.now()
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_INICIO, actor=conductor
        )

        _notificar_pasajeros_viaje(
            viaje=viaje,
            pasajeros=_obtener_pasajeros_reservados(viaje),
            titulo='Conductor en punto de encuentro',
            mensaje=(
                f'{conductor.nombre_completo} ha llegado al punto de '
                f'encuentro en {viaje.origen}.'
            ),
            tipo='viaje_iniciado',
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion=_enlace_seguimiento_pasajero(viaje.id),
        )

        return viaje


def partir_en_viaje(viaje_id: int, conductor: Usuario) -> Viaje:
    """Transicion: iniciado -> en_viaje. Idempotente."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede actualizar su salida.',
        )
        if viaje.estado == Viaje.ESTADO_EN_VIAJE:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_EN_VIAJE)

        viaje.estado = Viaje.ESTADO_EN_VIAJE
        viaje.en_viaje_en = timezone.now()
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_INICIO,
            actor=conductor, fase='en_viaje',
        )

        _notificar_pasajeros_viaje(
            viaje=viaje,
            pasajeros=_obtener_pasajeros_reservados(viaje),
            titulo='Viaje en camino',
            mensaje=(
                f'El vehículo ha iniciado el trayecto hacia {viaje.destino}.'
            ),
            tipo='viaje_en_viaje',
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion=_enlace_seguimiento_pasajero(viaje.id),
        )

        return viaje


def terminar_viaje(viaje_id: int, conductor: Usuario) -> Viaje:
    """Transicion: en_viaje -> terminado. Idempotente."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede finalizarlo.',
        )
        if viaje.estado == Viaje.ESTADO_TERMINADO:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_TERMINADO)

        viaje.estado = Viaje.ESTADO_TERMINADO
        viaje.terminado_en = timezone.now()
        viaje.activo = False
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_TERMINO, actor=conductor
        )

        _notificar_pasajeros_viaje(
            viaje=viaje,
            pasajeros=_obtener_pasajeros_reservados(viaje),
            titulo='Viaje finalizado',
            mensaje=(
                f'Has llegado a tu destino ({viaje.destino}). '
                '¡Gracias por viajar con InRuta!'
            ),
            tipo='viaje_terminado',
            prioridad=PRIORIDAD_ALERTA_MEDIA,
            enlace_accion=_enlace_seguimiento_pasajero(viaje.id),
        )

        return viaje


# ============================================================================
# BLOQUE 4: CANCELACIONES CON REGISTRO DE AUDITORIA Y PENALIZACION
# ============================================================================


def cancelar_reserva_pasajero(
    viaje_id: int,
    pasajero: Usuario,
    motivo: str = 'Cancelación por parte del pasajero',
) -> tuple[Viaje, bool]:
    """Cancela la reserva o solicitud de un pasajero y restituye el cupo."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado(viaje_id)
        reserva = _obtener_reserva_bloqueada(
            viaje,
            'No tienes una reserva o solicitud activa en este viaje.',
            pasajero=pasajero,
            estado__in=[
                ReservaViaje.Estado.PENDIENTE,
                ReservaViaje.Estado.RESERVADO,
                ReservaViaje.Estado.A_BORDO,
            ],
        )

        estados_inactivos = (
            Viaje.ESTADO_TERMINADO,
            Viaje.ESTADO_CANCELADO,
            Viaje.ESTADO_NO_REALIZADO,
        )
        if viaje.estado in estados_inactivos:
            raise ValidationError(
                'No se puede cancelar una reserva en un viaje ya '
                'finalizado o cancelado.'
            )

        era_pendiente = reserva.estado == ReservaViaje.Estado.PENDIENTE
        aplica_penalizacion = (
            False
            if era_pendiente
            else calcular_penalizacion_cancelacion(viaje.estado)
        )

        HistorialCancelacionViaje.objects.create(
            viaje=viaje,
            actor=pasajero,
            es_conductor=False,
            motivo=motivo,
            estado_anterior=viaje.estado,
            penalizacion_aplicada=aplica_penalizacion,
        )

        reserva.estado = ReservaViaje.Estado.CANCELADO
        reserva.save()

        viaje.cupos += 1
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            actor=pasajero, afectado=pasajero,
            penalizado=aplica_penalizacion,
        )

        enviar_alerta_focalizada(
            usuario=viaje.conductor,
            titulo='Solicitud / Cupo Liberado',
            mensaje=(
                f'{pasajero.nombre_completo} ha cancelado su '
                f"{'solicitud' if era_pendiente else 'reserva'} para el viaje "
                f'a {viaje.destino}.'
            ),
            tipo='cupo_liberado',
            viaje=viaje,
            prioridad=PRIORIDAD_ALERTA_MEDIA,
        )

        return viaje, aplica_penalizacion


def cancelar_viaje_conductor(
    viaje_id: int,
    conductor: Usuario,
    motivo: str = 'Cancelación por el conductor',
    detalles: str = '',
) -> tuple[Viaje, bool]:
    """Cancela el viaje completo por parte del conductor."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor puede cancelar este viaje.',
        )

        estados_inactivos = (
            Viaje.ESTADO_TERMINADO,
            Viaje.ESTADO_CANCELADO,
            Viaje.ESTADO_NO_REALIZADO,
        )
        if viaje.estado in estados_inactivos:
            raise ValidationError(
                'El viaje ya se encuentra terminado o cancelado.'
            )

        aplica_penalizacion = calcular_penalizacion_cancelacion(viaje.estado)
        estado_previo = viaje.estado

        HistorialCancelacionViaje.objects.create(
            viaje=viaje,
            actor=conductor,
            es_conductor=True,
            motivo=motivo,
            detalles=detalles,
            estado_anterior=estado_previo,
            penalizacion_aplicada=aplica_penalizacion,
        )

        reservas_afectadas = list(
            viaje.reservas_detalle.select_for_update().filter(
                estado__in=[
                    ReservaViaje.Estado.PENDIENTE,
                    ReservaViaje.Estado.RESERVADO,
                    ReservaViaje.Estado.A_BORDO,
                ]
            ).select_related('pasajero')
        )
        pasajeros_afectados = [r.pasajero for r in reservas_afectadas]

        viaje.estado = Viaje.ESTADO_CANCELADO
        viaje.cancelado_en = timezone.now()
        viaje.motivo_cancelacion = motivo
        viaje.activo = False
        viaje.save()

        for reserva in reservas_afectadas:
            reserva.estado = ReservaViaje.Estado.CANCELADO
            reserva.save(update_fields=['estado'])

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
            actor=conductor, penalizado=aplica_penalizacion, motivo=motivo,
        )

        _notificar_pasajeros_viaje(
            viaje=viaje,
            pasajeros=pasajeros_afectados,
            titulo='Viaje Cancelado',
            mensaje=(
                f'El viaje hacia {viaje.destino} ha sido cancelado '
                f'por el conductor. Motivo: {motivo}'
            ),
            tipo='viaje_cancelado',
            prioridad='urgente',
        )

        return viaje, aplica_penalizacion


# ============================================================================
# BLOQUE 5: SEGUIMIENTO INDIVIDUAL DE PASAJEROS (DESCENSO Y CONFIRMACION)
# ============================================================================


def marcar_pasajero_descendido(
    viaje_id: int, conductor: Usuario, pasajero_id: int
) -> ReservaViaje:
    """El conductor marca la bajada de un pasajero en su parada."""
    with transaction.atomic():
        viaje = _obtener_viaje_bloqueado_conductor(
            viaje_id, conductor,
            'Solo el conductor del viaje puede registrar '
            'bajadas de pasajeros.',
        )
        reserva = _obtener_reserva_bloqueada(
            viaje,
            'No se encontró una reserva activa para este pasajero '
            'en este viaje.',
            pasajero_id=pasajero_id,
            estado__in=[
                ReservaViaje.Estado.RESERVADO,
                ReservaViaje.Estado.A_BORDO,
            ],
        )

        reserva.estado = ReservaViaje.Estado.DESCENDIDO
        reserva.bajado_en = timezone.now()
        reserva.save()

        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo='¿Llegaste a tu destino?',
            mensaje=(
                f'El conductor marcó tu bajada en '
                f'{reserva.punto_bajada or viaje.destino}. '
                'Confirma que llegaste bien.'
            ),
            tipo='pasajero_descendido',
            viaje=viaje,
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion=_enlace_seguimiento_pasajero(viaje.id),
        )

        return reserva


def confirmar_llegada_pasajero(
    viaje_id: int, pasajero: Usuario
) -> ReservaViaje:
    """El pasajero confirma llegada a su destino final (idempotente)."""
    with transaction.atomic():
        reserva = (
            ReservaViaje.objects.select_for_update()
            .filter(viaje_id=viaje_id, pasajero=pasajero)
            .order_by('-creado_en')
            .first()
        )
        if not reserva:
            raise ValidationError(
                'No tienes ninguna reserva registrada en este viaje.'
            )

        if reserva.estado == ReservaViaje.Estado.CONFIRMADO:
            return reserva

        if reserva.estado not in [
            ReservaViaje.Estado.DESCENDIDO,
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
        ]:
            raise ValidationError(
                'No puedes confirmar la llegada si la reserva no está activa.'
            )

        reserva.estado = ReservaViaje.Estado.CONFIRMADO
        reserva.confirmado_en = timezone.now()
        reserva.save()

        enviar_alerta_focalizada(
            usuario=reserva.viaje.conductor,
            titulo='Llegada Confirmada',
            mensaje=(
                f'{pasajero.nombre_completo} ha confirmado su '
                'llegada conforme.'
            ),
            tipo='llegada_confirmada',
            viaje=reserva.viaje,
            prioridad='baja',
        )

        return reserva
