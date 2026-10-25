import hashlib
import logging
from datetime import datetime
from django.db import transaction
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone

from .models import Viaje, Usuario, Alerta, RegistroEventoViaje, HistorialCancelacionViaje, ReservaViaje
from .validators import validar_transicion_estado, calcular_penalizacion_cancelacion
from .trazabilidad import registrar_evento_viaje

logger = logging.getLogger(__name__)


# ============================================================================
# BLOQUE 1: DESPACHO Y DEDUPLICACIÓN DE ALERTAS FOCALIZADAS
# ============================================================================

def generar_hash_alerta(usuario_id, tipo, viaje_id):
    """
    Genera un hash único SHA-256 basado en usuario, tipo, viaje y fecha/hora (redondeada a 5 minutos)
    para evitar enviar alertas duplicadas por errores de red o reintentos rápidos.
    """
    marca_tiempo_5min = timezone.now().strftime('%Y%m%d%H') + str(timezone.now().minute // 5)
    cadena_base = f"{usuario_id}:{tipo}:{viaje_id or 'none'}:{marca_tiempo_5min}"
    return hashlib.sha256(cadena_base.encode('utf-8')).hexdigest()


def enviar_alerta_focalizada(usuario, titulo, mensaje, tipo, viaje=None, prioridad='media', enlace_accion=''):
    """
    Crea una alerta para un usuario específico verificando deduplicación.
    Solo alerta a usuarios directamente involucrados (evitando spam).
    """
    hash_dedup = generar_hash_alerta(usuario.id, tipo, viaje.id if viaje else None)

    # Si ya existe una alerta idéntica reciente con ese hash, la ignoramos silenciosamente
    if Alerta.objects.filter(usuario=usuario, hash_deduplicacion=hash_dedup).exists():
        logger.info(f"Alerta duplicada omitida para usuario {usuario.id} con hash {hash_dedup}")
        return None

    return Alerta.objects.create(
        usuario=usuario,
        titulo=titulo,
        mensaje=mensaje,
        tipo=tipo,
        viaje=viaje,
        prioridad=prioridad,
        enlace_accion=enlace_accion,
        hash_deduplicacion=hash_dedup
    )


# ============================================================================
# BLOQUE 2: RESERVA CONCURRENTE CON BLOQUEO A NIVEL DE FILA
# ============================================================================

def reservar_cupo(viaje_id, pasajero, punto_bajada=None):
    """
    Crea una solicitud de reserva en estado 'pendiente' y retiene el cupo.
    NO agrega al pasajero a viaje.pasajeros todavía (protección de datos).
    """
    with transaction.atomic():
        try:
            viaje = Viaje.objects.select_for_update().get(pk=viaje_id)
        except Viaje.DoesNotExist:
            raise ValidationError("El viaje solicitado no existe.")

        if viaje.estado != Viaje.ESTADO_PROGRAMADO:
            raise ValidationError("Solo se pueden solicitar cupos en viajes programados.")

        if viaje.conductor_id == pasajero.id:
            raise ValidationError("No puedes reservar un cupo en tu propio viaje.")

        reserva_existente = ReservaViaje.objects.filter(
            viaje=viaje, pasajero=pasajero, estado__in=['pendiente', 'reservado', 'a_bordo']
        ).first()
        if reserva_existente:
            if reserva_existente.estado == 'pendiente':
                raise ValidationError("Ya tienes una solicitud pendiente para este viaje. Espera la confirmación del conductor.")
            raise ValidationError("Ya tienes un cupo confirmado en este viaje.")

        if viaje.cupos <= 0:
            raise ValidationError("No quedan cupos disponibles para este viaje.")

        # Retenemos el cupo temporalmente
        viaje.cupos -= 1
        viaje.save()

        # Creamos la reserva como PENDIENTE
        reserva = ReservaViaje.objects.create(
            viaje=viaje,
            pasajero=pasajero,
            punto_bajada=punto_bajada or viaje.destino,
            estado='pendiente'
        )

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_RESERVA,
            actor=pasajero, afectado=pasajero, cupos_restantes=viaje.cupos,
            detalles={'estado': 'pendiente', 'punto_bajada': reserva.punto_bajada}
        )

        # Notificar al conductor de la solicitud entrante
        enviar_alerta_focalizada(
            usuario=viaje.conductor,
            titulo="Nueva solicitud de reserva",
            mensaje=f"{pasajero.nombre_completo} ({pasajero.carrera or 'Estudiante'}) ha solicitado unirse a tu viaje a {viaje.destino}.",
            tipo='solicitud_reserva',
            viaje=viaje,
            prioridad='alta',
            enlace_accion=f"/viaje/{viaje.id}/activo/"
        )

        return reserva


def aceptar_solicitud_reserva(viaje_id, conductor, pasajero_id):
    """
    El conductor acepta al pasajero: pasa a 'reservado', se añade a viaje.pasajeros
    y se notifica liberando los datos de contacto y seguimiento.
    """
    with transaction.atomic():
        try:
            viaje = Viaje.objects.select_for_update().get(pk=viaje_id)
        except Viaje.DoesNotExist:
            raise ValidationError("El viaje solicitado no existe.")
        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede aceptar solicitudes.")
        try:
            reserva = ReservaViaje.objects.select_for_update().get(
                viaje=viaje, pasajero_id=pasajero_id, estado='pendiente'
            )
        except ReservaViaje.DoesNotExist:
            raise ValidationError("No se encontró una solicitud pendiente para este pasajero.")
        reserva.estado = 'reservado'
        reserva.save()
        viaje.pasajeros.add(reserva.pasajero)
        viaje.save()
        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_RESERVA,
            actor=conductor, afectado=reserva.pasajero,
            detalles={'accion': 'aceptada', 'conductor': conductor.nombre_completo}
        )
        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo="¡Solicitud aceptada!",
            mensaje=f"{conductor.nombre_completo} ha aceptado tu solicitud hacia {viaje.destino}. Ya puedes ver los datos de contacto.",
            tipo='reserva_aceptada',
            viaje=viaje,
            prioridad='alta',
            enlace_accion=f"/viaje/{viaje.id}/seguimiento/"
        )
        return reserva
def rechazar_solicitud_reserva(viaje_id, conductor, pasajero_id, motivo="Cupo no disponible"):
    """
    El conductor rechaza la solicitud: pasa a 'rechazado', se devuelve el cupo retenido
    y se notifica al pasajero.
    """
    with transaction.atomic():
        try:
            viaje = Viaje.objects.select_for_update().get(pk=viaje_id)
        except Viaje.DoesNotExist:
            raise ValidationError("El viaje solicitado no existe.")
        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede rechazar solicitudes.")
        try:
            reserva = ReservaViaje.objects.select_for_update().get(
                viaje=viaje, pasajero_id=pasajero_id, estado='pendiente'
            )
        except ReservaViaje.DoesNotExist:
            raise ValidationError("No se encontró una solicitud pendiente para este pasajero.")
        reserva.estado = 'rechazado'
        reserva.save()
        # Restituir el cupo retenido
        viaje.cupos += 1
        viaje.save()
        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            actor=conductor, afectado=reserva.pasajero,
            detalles={'accion': 'rechazada', 'motivo': motivo}
        )
        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo="Solicitud de viaje no aceptada",
            mensaje=f"Tu solicitud para el viaje hacia {viaje.destino} no pudo ser aceptada por el conductor.",
            tipo='reserva_rechazada',
            viaje=viaje,
            prioridad='media'
        )
        return reserva

# ============================================================================
# BLOQUE 3: CONTROL DE CICLO DE VIDA (IDEMPOTENTE Y EXCLUSIVO DEL CONDUCTOR)
# ============================================================================

def iniciar_viaje(viaje_id, conductor):
    """
    Transición: programado -> iniciado (Conductor en punto de encuentro / estacionamiento).
    Es idempotente: si ya está iniciado, no hace nada ni duplica eventos.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede iniciarlo.")

        # Idempotencia
        if viaje.estado == Viaje.ESTADO_INICIADO:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_INICIADO)

        viaje.estado = Viaje.ESTADO_INICIADO
        viaje.iniciado_en = timezone.now()
        viaje.save()

        registrar_evento_viaje(viaje, RegistroEventoViaje.EVENTO_INICIO, actor=conductor)

        # Notificar únicamente a los pasajeros reservados
        for pasajero in viaje.pasajeros.all():
            enviar_alerta_focalizada(
                usuario=pasajero,
                titulo="Conductor en punto de encuentro",
                mensaje=f"{conductor.nombre_completo} ha llegado al punto de encuentro en {viaje.origen}.",
                tipo='viaje_iniciado',
                viaje=viaje,
                prioridad='alta',
                enlace_accion=f"/viajes/{viaje.id}/seguimiento/"
            )

        return viaje


def partir_en_viaje(viaje_id, conductor):
    """
    Transición: iniciado -> en_viaje (Doble validación: vehículo sale de la sede a carretera).
    Es idempotente.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede actualizar su salida.")

        # Idempotencia
        if viaje.estado == Viaje.ESTADO_EN_VIAJE:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_EN_VIAJE)

        viaje.estado = Viaje.ESTADO_EN_VIAJE
        viaje.en_viaje_en = timezone.now()
        viaje.save()

        registrar_evento_viaje(viaje, RegistroEventoViaje.EVENTO_INICIO, actor=conductor, fase='en_viaje')

        # Notificar a los pasajeros
        for pasajero in viaje.pasajeros.all():
            enviar_alerta_focalizada(
                usuario=pasajero,
                titulo="Viaje en camino",
                mensaje=f"El vehículo ha iniciado el trayecto hacia {viaje.destino}.",
                tipo='viaje_en_viaje',
                viaje=viaje,
                prioridad='alta',
                enlace_accion=f"/viajes/{viaje.id}/seguimiento/"
            )

        return viaje


def terminar_viaje(viaje_id, conductor):
    """
    Transición: en_viaje -> terminado (Llegada al destino final).
    Es idempotente.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede finalizarlo.")

        # Idempotencia
        if viaje.estado == Viaje.ESTADO_TERMINADO:
            return viaje

        validar_transicion_estado(viaje.estado, Viaje.ESTADO_TERMINADO)

        viaje.estado = Viaje.ESTADO_TERMINADO
        viaje.terminado_en = timezone.now()
        viaje.activo = False
        viaje.save()

        registrar_evento_viaje(viaje, RegistroEventoViaje.EVENTO_TERMINO, actor=conductor)

        # Notificar a los pasajeros
        for pasajero in viaje.pasajeros.all():
            enviar_alerta_focalizada(
                usuario=pasajero,
                titulo="Viaje finalizado",
                mensaje=f"Has llegado a tu destino ({viaje.destino}). ¡Gracias por viajar con InRuta!",
                tipo='viaje_terminado',
                viaje=viaje,
                prioridad='media',
                enlace_accion=f"/viajes/{viaje.id}/seguimiento/"
            )

        return viaje


# ============================================================================
# BLOQUE 4: CANCELACIONES CON REGISTRO DE AUDITORÍA Y PENALIZACIÓN
# ============================================================================

def cancelar_reserva_pasajero(viaje_id, pasajero, motivo="Cancelación por parte del pasajero"):
    """
    Cancela la reserva o solicitud pendiente de un pasajero y restituye el cupo.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        try:
            reserva = ReservaViaje.objects.select_for_update().get(
                viaje=viaje, pasajero=pasajero, estado__in=['pendiente', 'reservado', 'a_bordo']
            )
        except ReservaViaje.DoesNotExist:
            raise ValidationError("No tienes una reserva o solicitud activa en este viaje.")

        if viaje.estado in (Viaje.ESTADO_TERMINADO, Viaje.ESTADO_CANCELADO):
            raise ValidationError("No se puede cancelar una reserva en un viaje ya finalizado o cancelado.")

        era_pendiente = (reserva.estado == 'pendiente')
        aplica_penalizacion = False if era_pendiente else calcular_penalizacion_cancelacion(viaje.estado)

        HistorialCancelacionViaje.objects.create(
            viaje=viaje,
            actor=pasajero,
            es_conductor=False,
            motivo=motivo,
            estado_anterior=viaje.estado,
            penalizacion_aplicada=aplica_penalizacion
        )

        reserva.estado = 'cancelado'
        reserva.save()

        if not era_pendiente:
            viaje.pasajeros.remove(pasajero)
        viaje.cupos += 1
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            actor=pasajero, afectado=pasajero, penalizado=aplica_penalizacion
        )

        enviar_alerta_focalizada(
            usuario=viaje.conductor,
            titulo="Solicitud / Cupo Liberado",
            mensaje=f"{pasajero.nombre_completo} ha cancelado su {'solicitud' if era_pendiente else 'reserva'} para el viaje a {viaje.destino}.",
            tipo='cupo_liberado',
            viaje=viaje,
            prioridad='media'
        )

        return viaje, aplica_penalizacion


def cancelar_viaje_conductor(viaje_id, conductor, motivo="Cancelación por el conductor", detalles=""):
    """
    Cancela el viaje completo por parte del conductor.
    Aplica penalización si el viaje ya estaba iniciado o en ruta.
    Notifica con urgencia a todos los pasajeros que tenían reserva.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor puede cancelar este viaje.")

        if viaje.estado in (Viaje.ESTADO_TERMINADO, Viaje.ESTADO_CANCELADO):
            raise ValidationError("El viaje ya se encuentra terminado o cancelado.")

        aplica_penalizacion = calcular_penalizacion_cancelacion(viaje.estado)
        estado_previo = viaje.estado

        # Registrar auditoría de cancelación
        HistorialCancelacionViaje.objects.create(
            viaje=viaje,
            actor=conductor,
            es_conductor=True,
            motivo=motivo,
            detalles=detalles,
            estado_anterior=estado_previo,
            penalizacion_aplicada=aplica_penalizacion
        )

        # Actualizar estado del viaje
        viaje.estado = Viaje.ESTADO_CANCELADO
        viaje.cancelado_en = timezone.now()
        viaje.motivo_cancelacion = motivo
        viaje.activo = False
        viaje.save()

        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
            actor=conductor, penalizado=aplica_penalizacion, motivo=motivo
        )

        # Notificar a todos los pasajeros con prioridad urgente
        for pasajero in viaje.pasajeros.all():
            enviar_alerta_focalizada(
                usuario=pasajero,
                titulo="Viaje Cancelado",
                mensaje=f"El viaje hacia {viaje.destino} ha sido cancelado por el conductor. Motivo: {motivo}",
                tipo='viaje_cancelado',
                viaje=viaje,
                prioridad='urgente'
            )

        return viaje, aplica_penalizacion

# ============================================================================
# BLOQUE 5: SEGUIMIENTO INDIVIDUAL DE PASAJEROS (DESCENSO Y CONFIRMACIÓN)
# ============================================================================

def marcar_pasajero_descendido(viaje_id, conductor, pasajero_id):
    """
    El conductor marca desde su panel que un pasajero específico ya se bajó en su parada.
    El viaje general continúa 'en_viaje', pero ese pasajero pasa a 'descendido'.
    """
    with transaction.atomic():
        viaje = Viaje.objects.select_for_update().get(pk=viaje_id)

        if viaje.conductor_id != conductor.id:
            raise PermissionDenied("Solo el conductor del viaje puede registrar bajadas de pasajeros.")

        try:
            reserva = ReservaViaje.objects.select_for_update().get(
                viaje=viaje, pasajero_id=pasajero_id, estado__in=['reservado', 'a_bordo']
            )
        except ReservaViaje.DoesNotExist:
            raise ValidationError("No se encontró una reserva activa para este pasajero en este viaje.")

        reserva.estado = 'descendido'
        reserva.bajado_en = timezone.now()
        reserva.save()

        # Notificar al pasajero para que confirme en su pantalla
        enviar_alerta_focalizada(
            usuario=reserva.pasajero,
            titulo="¿Llegaste a tu destino?",
            mensaje=f"El conductor marcó tu bajada en {reserva.punto_bajada or viaje.destino}. Confirma que llegaste bien.",
            tipo='pasajero_descendido',
            viaje=viaje,
            prioridad='alta',
            enlace_accion=f"/viajes/{viaje.id}/seguimiento/"
        )

        return reserva


def confirmar_llegada_pasajero(viaje_id, pasajero):
    """
    El pasajero confirma que se bajó y llegó a su destino final.
    Es idempotente: si ya confirmó, no arroja error.
    """
    with transaction.atomic():
        try:
            reserva = ReservaViaje.objects.select_for_update().get(
                viaje_id=viaje_id, pasajero=pasajero
            )
        except ReservaViaje.DoesNotExist:
            raise ValidationError("No tienes ninguna reserva registrada en este viaje.")

        # Idempotencia
        if reserva.estado == 'confirmado':
            return reserva

        reserva.estado = 'confirmado'
        reserva.confirmado_en = timezone.now()
        reserva.save()

        # Notificar al conductor que el pasajero confirmó su llegada
        enviar_alerta_focalizada(
            usuario=reserva.viaje.conductor,
            titulo="Llegada Confirmada",
            mensaje=f"{pasajero.nombre_completo} ha confirmado su llegada conforme.",
            tipo='llegada_confirmada',
            viaje=reserva.viaje,
            prioridad='baja'
        )

        return reserva