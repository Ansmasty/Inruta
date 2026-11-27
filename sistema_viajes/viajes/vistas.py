from __future__ import annotations

import logging
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import (
    HttpRequest,
    HttpResponse,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from alertas.models import Alerta
from alertas.servicios import generar_hash_alerta
from cuentas.models import Usuario
from nucleo.constantes import (
    ESTACIONAMIENTOS_POR_SEDE,
    ESTACIONAMIENTO_POR_DEFECTO,
    PRIORIDAD_ALERTA_MEDIA,
)
from nucleo.decoradores import solo_post
from nucleo.http import es_peticion_ajax
from trazabilidad.models import RegistroEventoViaje
from trazabilidad.servicios import registrar_evento_viaje

from . import servicios as servicios_viaje
from .acciones import ResultadoAccionViaje, ejecutar_accion_viaje
from .models import ReservaViaje, TrayectoGeografico, Viaje
from .validadores import validar_cupos, validar_hora_viaje

registrador = logging.getLogger('usuarios.viajes')

COORDENADAS_SALIDA_SEDE: list[float] = [-36.7820, -73.0755]

COORDENADAS_COMUNAS_RESPALDO: dict[str, list[float]] = {
    'Estacionamiento Principal': [-36.7820, -73.0755],
    'Estacionamiento Torre A': [-36.7820, -73.0755],
    'Estacionamiento Torre B': [-36.7820, -73.0755],
    'Arauco': [-37.2464, -73.3175],
    'Cañete': [-37.8014, -73.3961],
    'Chiguayante': [-36.9157, -73.0239],
    'Concepción': [-36.8270, -73.0503],
    'Contulmo': [-38.0131, -73.2269],
    'Coronel': [-37.0305, -73.1408],
    'Curanilahue': [-37.4778, -73.3444],
    'Florida': [-36.8228, -72.6625],
    'Hualpén': [-36.7937, -73.0978],
    'Hualqui': [-36.9758, -72.9383],
    'Lebu': [-37.6083, -73.6536],
    'Los Álamos': [-37.6272, -73.4619],
    'Lota': [-37.0944, -73.1583],
    'Penco': [-36.7378, -72.9961],
    'San Pedro de la Paz': [-36.8407, -73.1042],
    'Santa Juana': [-37.1764, -72.9386],
    'Talcahuano': [-36.7249, -73.1168],
    'Tomé': [-36.6178, -72.9567],
    'Tirúa': [-38.3411, -73.4908],
}


def obtener_catalogo_coordenadas() -> dict[str, list[float]]:
    """Retorna catalogo de coordenadas combinando BD y respaldo."""
    catalogo: dict[str, list[float]] = dict(COORDENADAS_COMUNAS_RESPALDO)
    try:
        trayectos = TrayectoGeografico.objects.filter(activo=True)
        for trayecto in trayectos:
            coords = trayecto.coordenadas_destino
            if isinstance(coords, list) and len(coords) == 2:
                catalogo[trayecto.comuna_destino] = [
                    float(coords[0]),
                    float(coords[1]),
                ]
            elif (
                isinstance(coords, dict)
                and 'lat' in coords
                and 'lng' in coords
            ):
                catalogo[trayecto.comuna_destino] = [
                    float(coords['lat']),
                    float(coords['lng']),
                ]
    except Exception:
        pass
    return catalogo


def _obtener_usuario_autenticado(request: HttpRequest) -> Usuario:
    """Retorna el usuario autenticado validando su tipo para mypy."""
    usuario = request.user
    assert isinstance(usuario, Usuario)
    return usuario


def _renderizar_inicio_conductor(
    request: HttpRequest,
    error: str | None = None,
    status: int = 200,
) -> HttpResponse:
    """Renderiza el inicio del conductor siempre con estacionamientos."""
    usuario = _obtener_usuario_autenticado(request)
    estacionamientos = ESTACIONAMIENTOS_POR_SEDE.get(
        usuario.sede, [ESTACIONAMIENTO_POR_DEFECTO]
    )
    contexto: dict[str, Any] = {'estacionamientos': estacionamientos}
    if error is not None:
        contexto['error'] = error
    return render(
        request,
        'viajes/inicio_conductor.html',
        contexto,
        status=status,
    )


@login_required
def registrar_viaje(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        origen = request.POST.get('origen') or ''
        destino = request.POST.get('destino') or ''
        hora = request.POST.get('hora')
        cupos = request.POST.get('cupos')

        conductor_id = request.user.id

        if not conductor_id:
            return _renderizar_inicio_conductor(
                request, 'Conductor no identificado'
            )

        try:
            conductor = Usuario.objects.get(id=conductor_id)
        except Usuario.DoesNotExist:
            return _renderizar_inicio_conductor(
                request, 'Conductor no encontrado'
            )

        try:
            cupos_int = int(cupos)  # type: ignore[arg-type]
            validar_cupos(cupos_int)
        except (ValueError, TypeError):
            return _renderizar_inicio_conductor(
                request,
                'El número de cupos debe estar entre 0 y 8.',
                status=400,
            )
        except ValidationError as error_cupos:
            return _renderizar_inicio_conductor(
                request, str(error_cupos.message), status=400
            )

        try:
            hora_valida = validar_hora_viaje(hora)
        except ValidationError as error_hora:
            return _renderizar_inicio_conductor(
                request, str(error_hora.message), status=400
            )

        try:
            viaje = Viaje.objects.create(
                origen=origen,
                destino=destino,
                hora=hora_valida,
                cupos=cupos_int,
                conductor_id=conductor.id,
            )
            registrar_evento_viaje(
                viaje,
                RegistroEventoViaje.EVENTO_CREACION,
                actor=conductor,
                origen=origen,
                destino=destino,
                cupos=cupos_int,
            )

            destinatarios = (
                Usuario.objects.filter(is_active=True, sede=conductor.sede)
                .exclude(id=conductor.id)
            )
            ahora = timezone.now()
            nuevas_alertas = [
                Alerta(
                    usuario=destinatario,
                    titulo='Nuevo viaje disponible',
                    mensaje=(
                        f'Un nuevo viaje desde {origen} hacia {destino} '
                        f'a las {hora}, ha sido registrado por '
                        f'{conductor.nombre_completo}.'
                    ),
                    viaje=viaje,
                    tipo='nuevo_viaje',
                    prioridad=PRIORIDAD_ALERTA_MEDIA,
                    hash_deduplicacion=generar_hash_alerta(
                        destinatario.id,
                        'nuevo_viaje',
                        viaje.id,
                        momento=ahora,
                    ),
                )
                for destinatario in destinatarios
            ]
            if nuevas_alertas:
                try:
                    Alerta.objects.bulk_create(
                        nuevas_alertas,
                        batch_size=500,
                        ignore_conflicts=True,
                    )
                except IntegrityError as error_alerta:
                    registrador.warning(
                        'Alerta duplicada omitida por conflicto: %s',
                        error_alerta,
                    )

            return redirect('destinos_conductor')
        except IntegrityError as error_bd:
            registrador.error("Error al registrar el viaje: %s", error_bd)
            return _renderizar_inicio_conductor(
                request, 'Error al registrar el viaje'
            )

    return _renderizar_inicio_conductor(request)


@login_required
@solo_post
def reservar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    punto_bajada = request.POST.get('punto_bajada', '').strip() or None
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        servicios_viaje.reservar_cupo(
            viaje_id, usuario, punto_bajada=punto_bajada
        )
        return ('¡Solicitud enviada con éxito!', {}, False)

    try:
        return ejecutar_accion_viaje(
            request, _accion, 'inicio_pasajero',
            excepciones_controladas=(ValidationError,),
        )
    except Exception:
        registrador.exception(
            'Error inesperado al reservar viaje %s', viaje_id
        )
        mensaje_error = (
            'Ocurrió un error al procesar la reserva. Inténtalo nuevamente.'
        )
        if es_peticion_ajax(request):
            return JsonResponse(
                {'success': False, 'message': mensaje_error}, status=500
            )
        messages.error(request, mensaje_error)
        return redirect('inicio_pasajero')


@login_required
@solo_post
def cancelar_reserva(request: HttpRequest, viaje_id: int) -> HttpResponse:
    motivo = (
        request.POST.get('motivo', '').strip()
        or 'Cancelación voluntaria por el pasajero'
    )
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        _, fue_penalizado = servicios_viaje.cancelar_reserva_pasajero(
            viaje_id, usuario, motivo=motivo
        )
        if fue_penalizado:
            mensaje = (
                'Tu reserva fue cancelada. Ten presente que aplicó '
                'penalización por cancelación tardía.'
            )
        else:
            mensaje = 'Tu reserva fue cancelada exitosamente.'
        return (mensaje, {'penalizado': fue_penalizado}, fue_penalizado)

    return ejecutar_accion_viaje(
        request, _accion, 'inicio_pasajero',
        excepciones_controladas=(ValidationError,),
    )


@login_required
@solo_post
def eliminar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    """Cancela un viaje del conductor manteniendo la trazabilidad historica."""
    motivo = request.POST.get('motivo', 'Cancelado por el conductor').strip()
    detalles = request.POST.get('detalles', '').strip()
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        _, fue_penalizado = servicios_viaje.cancelar_viaje_conductor(
            viaje_id, usuario, motivo=motivo, detalles=detalles
        )
        mensaje = (
            'El viaje ha sido cancelado y los pasajeros han sido notificados.'
        )
        if fue_penalizado:
            mensaje += (
                ' Aplica penalización por cancelación con el viaje ya '
                'iniciado.'
            )
        return (mensaje, {'penalizado': fue_penalizado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinos_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


@login_required
@solo_post
def accion_iniciar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.iniciar_viaje(viaje_id, usuario)
        mensaje = (
            'Viaje iniciado. Se ha notificado a tus pasajeros que estás '
            'en el punto de encuentro.'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinos_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


@login_required
@solo_post
def accion_partir_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.partir_en_viaje(viaje_id, usuario)
        mensaje = (
            '¡En camino! El viaje ahora figura en ruta hacia el destino.'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinos_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


@login_required
@solo_post
def accion_terminar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.terminar_viaje(viaje_id, usuario)
        mensaje = (
            'El viaje ha finalizado con éxito. '
            '¡Gracias por compartir tu ruta!'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinos_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


@login_required
@solo_post
def accion_marcar_descenso(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.marcar_pasajero_descendido(
            viaje_id, usuario, pasajero_id
        )
        mensaje = (
            f'Se registró la bajada de {reserva.pasajero.nombre_completo}.'
        )
        return (mensaje, {'estado_reserva': reserva.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinos_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


@login_required
@solo_post
def accion_aceptar_reserva(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.aceptar_solicitud_reserva(
            viaje_id, usuario, pasajero_id
        )
        mensaje = (
            f'Has aceptado a {reserva.pasajero.nombre_completo} en tu viaje.'
        )
        return (mensaje, {'pasajero_id': pasajero_id}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'viaje_activo_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
        viaje_id=viaje_id,
    )


@login_required
@solo_post
def accion_rechazar_reserva(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    motivo = request.POST.get('motivo', '').strip() or 'Cupo no disponible'
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.rechazar_solicitud_reserva(
            viaje_id, usuario, pasajero_id, motivo=motivo
        )
        mensaje = (
            f'Has rechazado la solicitud de '
            f'{reserva.pasajero.nombre_completo}. El cupo ha sido liberado.'
        )
        return (mensaje, {'pasajero_id': pasajero_id}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'viaje_activo_conductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
        viaje_id=viaje_id,
    )


@login_required
@solo_post
def accion_confirmar_llegada(
    request: HttpRequest, viaje_id: int
) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)

    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.confirmar_llegada_pasajero(
            viaje_id, usuario
        )
        mensaje = '¡Has confirmado tu llegada conforme!'
        return (mensaje, {'estado_reserva': reserva.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'inicio_pasajero',
        excepciones_controladas=(ValidationError,),
    )


@login_required
def modificar_viaje(
    request: HttpRequest, viaje_id: int
) -> HttpResponse:
    """Permite al conductor modificar un viaje en estado programado."""
    usuario = _obtener_usuario_autenticado(request)
    estacionamientos = ESTACIONAMIENTOS_POR_SEDE.get(
        usuario.sede, [ESTACIONAMIENTO_POR_DEFECTO]
    )
    viaje = get_object_or_404(Viaje, id=viaje_id, conductor=usuario)

    if viaje.estado != Viaje.ESTADO_PROGRAMADO:
        return render(
            request,
            'viajes/modificar_viaje.html',
            {
                'viaje': viaje,
                'estacionamientos': estacionamientos,
                'error': (
                    'Solo se pueden modificar viajes en estado programado.'
                ),
            },
            status=400,
        )

    if request.method == 'POST':
        with transaction.atomic():
            viaje_bloqueado = (
                Viaje.objects.select_for_update()
                .filter(id=viaje_id, conductor=usuario)
                .first()
            )
            if not viaje_bloqueado:
                return render(
                    request,
                    'viajes/modificar_viaje.html',
                    {
                        'viaje': viaje,
                        'estacionamientos': estacionamientos,
                        'error': 'Viaje no encontrado.',
                    },
                    status=404,
                )

            if viaje_bloqueado.estado != Viaje.ESTADO_PROGRAMADO:
                return render(
                    request,
                    'viajes/modificar_viaje.html',
                    {
                        'viaje': viaje_bloqueado,
                        'estacionamientos': estacionamientos,
                        'error': (
                            'Solo se pueden modificar viajes en '
                            'estado programado.'
                        ),
                    },
                    status=400,
                )

            hora_raw = request.POST.get('hora')
            try:
                hora_valida = validar_hora_viaje(hora_raw)
            except ValidationError as err_hora:
                return render(
                    request,
                    'viajes/modificar_viaje.html',
                    {
                        'viaje': viaje_bloqueado,
                        'estacionamientos': estacionamientos,
                        'error': err_hora.message,
                    },
                    status=400,
                )

            cupos_raw = request.POST.get('cupos')
            try:
                nuevo_cupos = int(cupos_raw)  # type: ignore[arg-type]
                if nuevo_cupos < 0:
                    raise ValidationError(
                        'El número de cupos debe ser mayor o igual a 0.'
                    )
            except (ValueError, TypeError, ValidationError):
                return render(
                    request,
                    'viajes/modificar_viaje.html',
                    {
                        'viaje': viaje_bloqueado,
                        'estacionamientos': estacionamientos,
                        'error': (
                            'El número de cupos debe ser un número entero '
                            'mayor o igual a 0.'
                        ),
                    },
                    status=400,
                )

            reservas_activas = ReservaViaje.objects.filter(
                viaje=viaje_bloqueado,
                estado__in=ReservaViaje.ESTADOS_ACTIVOS,
            ).count()

            try:
                validar_cupos(nuevo_cupos + reservas_activas)
            except ValidationError as err_cupos:
                return render(
                    request,
                    'viajes/modificar_viaje.html',
                    {
                        'viaje': viaje_bloqueado,
                        'estacionamientos': estacionamientos,
                        'error': err_cupos.message,
                    },
                    status=400,
                )

            origen = request.POST.get('origen') or viaje_bloqueado.origen
            destino = request.POST.get('destino') or viaje_bloqueado.destino

            viaje_bloqueado.origen = origen
            viaje_bloqueado.destino = destino
            viaje_bloqueado.hora = hora_valida
            viaje_bloqueado.cupos = nuevo_cupos
            viaje_bloqueado.save()

            registrar_evento_viaje(
                viaje_bloqueado,
                RegistroEventoViaje.EVENTO_MODIFICACION,
                actor=usuario,
                origen=origen,
                destino=destino,
                cupos=nuevo_cupos,
            )
            return redirect('destinos_conductor')

    return render(
        request,
        'viajes/modificar_viaje.html',
        {
            'viaje': viaje,
            'estacionamientos': estacionamientos,
        },
    )


@login_required
def inicio_conductor(request: HttpRequest) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    request.session['rol_activo'] = 'conductor'
    sede_usuario = usuario.sede
    estacionamientos = ESTACIONAMIENTOS_POR_SEDE.get(
        sede_usuario, [ESTACIONAMIENTO_POR_DEFECTO]
    )
    return render(request, 'viajes/inicio_conductor.html', {
        'estacionamientos': estacionamientos,
    })


@login_required
def inicio_pasajero(request: HttpRequest) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    request.session['rol_activo'] = 'pasajero'
    consulta = request.GET.get('q')
    error = None
    nohayviajes = None
    if consulta:
        viajes = (
            Viaje.objects.select_related('conductor')
            .filter(
                Q(destino__icontains=consulta)
                | Q(origen__icontains=consulta),
                activo=True,
            )
            .order_by('-creado_en', '-id')
        )
        if not viajes:
            error = 'No se encontraron viajes'
    else:
        viajes = (
            Viaje.objects.select_related('conductor')
            .filter(activo=True)
            .order_by('-creado_en', '-id')
        )
        if not viajes:
            nohayviajes = 'Estamos a la espera de nuevos viajes'

    # Mapeo de reservas activas del usuario
    # (excluyendo canceladas y rechazadas)
    reservas_qs = (
        ReservaViaje.objects.filter(pasajero=usuario)
        .exclude(
            estado__in=[
                ReservaViaje.Estado.CANCELADO,
                ReservaViaje.Estado.RECHAZADO,
            ]
        )
        .order_by('-creado_en')
    )
    reservas_usuario = {}
    for r in reservas_qs:
        if r.viaje_id not in reservas_usuario:
            reservas_usuario[r.viaje_id] = r
    for v in viajes:
        setattr(v, 'mi_reserva', reservas_usuario.get(v.id))
    return render(
        request,
        'viajes/inicio_pasajero.html',
        {
            'viajes': viajes,
            'error': error,
            'nohayviajes': nohayviajes,
            'coordenadas_comunas': obtener_catalogo_coordenadas(),
        },
    )


@login_required
def vista_destinos(request: HttpRequest) -> HttpResponse:
    conductor = _obtener_usuario_autenticado(request)
    request.session['rol_activo'] = 'conductor'
    viajes = (
        Viaje.objects.filter(conductor=conductor, activo=True)
        .order_by('-creado_en', '-id')
    )
    nohayviajes = None
    if not viajes:
        nohayviajes = 'En este momento no tienes ningún viaje registrado'

    return render(
        request,
        'viajes/destinos_conductor.html',
        {'viajes': viajes, 'nohayviajes': nohayviajes},
    )


@login_required
def vista_viaje_activo_conductor(
    request: HttpRequest, viaje_id: int
) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    viaje = get_object_or_404(
        Viaje.objects.select_related('conductor'),
        id=viaje_id,
        conductor=usuario,
    )
    reservas = viaje.reservas_detalle.select_related('pasajero').all()
    solicitudes_pendientes = reservas.filter(
        estado=ReservaViaje.Estado.PENDIENTE
    )
    pasajeros_confirmados = reservas.filter(
        estado__in=ReservaViaje.ESTADOS_CONFIRMADOS
    )
    pasajeros_count = pasajeros_confirmados.filter(
        estado__in=[
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
        ]
    ).count()
    return render(request, 'viajes/viaje_activo_conductor.html', {
        'viaje': viaje,
        'reservas': reservas,
        'solicitudes_pendientes': solicitudes_pendientes,
        'pasajeros_confirmados': pasajeros_confirmados,
        'pasajeros_count': pasajeros_count,
    })


@login_required
def vista_seguimiento_pasajero(
    request: HttpRequest,
    viaje_id: int,
) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    viaje = get_object_or_404(
        Viaje.objects.select_related('conductor'), id=viaje_id
    )

    # Validar que tenga reserva confirmada
    reserva = viaje.reservas_detalle.filter(
        pasajero=usuario,
        estado__in=ReservaViaje.ESTADOS_CONFIRMADOS,
    ).first()
    if not reserva and usuario != viaje.conductor:
        mensaje_error = (
            'No tienes una reserva activa para seguir este viaje.'
        )
        if es_peticion_ajax(request):
            return JsonResponse(
                {'success': False, 'message': mensaje_error}, status=403
            )
        messages.error(request, mensaje_error)
        return redirect('inicio_pasajero')
    patente_original = viaje.conductor.patente or 'Sin Patente'
    if len(patente_original) >= 4:
        patente_ofuscada = (
            f'{patente_original[:2]} • • {patente_original[-2:]}'
        )
    else:
        patente_ofuscada = patente_original
    return render(request, 'viajes/seguimiento_pasajero.html', {
        'viaje': viaje,
        'reserva': reserva,
        'conductor': viaje.conductor,
        'patente_ofuscada': patente_ofuscada,
    })


@login_required
def historial_viajes(request: HttpRequest) -> HttpResponse:
    """Vista unificada del historial de viajes con evaluacion en memoria."""
    usuario = _obtener_usuario_autenticado(request)

    viajes_conductor = list(
        Viaje.objects.filter(conductor=usuario)
        .order_by('-fecha', '-creado_en')
    )
    reservas_pasajero = list(
        ReservaViaje.objects.filter(pasajero=usuario)
        .select_related('viaje', 'viaje__conductor')
        .order_by('-creado_en')
    )

    activos_conductor = [
        v for v in viajes_conductor
        if v.estado in (Viaje.ESTADO_INICIADO, Viaje.ESTADO_EN_VIAJE)
    ]
    activos_pasajero = [
        r for r in reservas_pasajero
        if r.viaje.estado in (Viaje.ESTADO_INICIADO, Viaje.ESTADO_EN_VIAJE)
        and r.estado in (
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
            ReservaViaje.Estado.DESCENDIDO,
        )
    ]
    proximos_conductor = [
        v for v in viajes_conductor
        if v.estado == Viaje.ESTADO_PROGRAMADO
    ]
    proximos_pasajero = [
        r for r in reservas_pasajero
        if r.viaje.estado == Viaje.ESTADO_PROGRAMADO
        and r.estado == ReservaViaje.Estado.RESERVADO
    ]
    terminados_conductor = [
        v for v in viajes_conductor
        if v.estado == Viaje.ESTADO_TERMINADO
    ]
    terminados_pasajero = [
        r for r in reservas_pasajero
        if r.viaje.estado == Viaje.ESTADO_TERMINADO
    ]
    cancelados_conductor = [
        v for v in viajes_conductor
        if v.estado == Viaje.ESTADO_CANCELADO
    ]
    cancelados_pasajero = [
        r for r in reservas_pasajero
        if r.viaje.estado == Viaje.ESTADO_CANCELADO
        or r.estado == ReservaViaje.Estado.CANCELADO
    ]

    return render(request, 'viajes/historial_viajes.html', {
        'activos_conductor': activos_conductor,
        'activos_pasajero': activos_pasajero,
        'proximos_conductor': proximos_conductor,
        'proximos_pasajero': proximos_pasajero,
        'terminados_conductor': terminados_conductor,
        'terminados_pasajero': terminados_pasajero,
        'cancelados_conductor': cancelados_conductor,
        'cancelados_pasajero': cancelados_pasajero,
        'total_activos': len(activos_conductor) + len(activos_pasajero),
        'total_proximos': len(proximos_conductor) + len(proximos_pasajero),
        'total_terminados': (
            len(terminados_conductor) + len(terminados_pasajero)
        ),
        'total_cancelados': (
            len(cancelados_conductor) + len(cancelados_pasajero)
        ),
    })
