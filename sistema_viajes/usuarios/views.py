from dataclasses import asdict
from datetime import date, timedelta
import hashlib
import html
import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import (
    HttpRequest,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
    JsonResponse,
)
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from . import servicios_viaje
from .impacto_institucional import ServicioImpactoInstitucional
from .models import (
    Alerta,
    HistorialExportacion,
    OtorgamientoRecompensa,
    Recompensa,
    RegistroEventoViaje,
    ReservaViaje,
    TokenUsuario,
    Usuario,
    Viaje,
)
from .ranking import construir_consulta_ranking, obtener_ranking
from .report_exports import exportar_reporte, previsualizar_reporte
from .services import FiltrosDashboard, ServicioDashboard
from .trazabilidad import registrar_evento_viaje
from .validators import validar_nombre_completo

registrador = logging.getLogger(__name__)

LIMITE_ALERTAS_PANEL = 25


def _es_administrador_modulo(usuario):
    return usuario.is_authenticated and usuario.is_staff


admin_required = user_passes_test(_es_administrador_modulo, login_url='admin_login')


def _filtros_dashboard(query_params):
    def clean_param(name, default=None):
        val = query_params.get(name)
        return default if not val or val == 'None' else val

    def parse_date(name):
        value = clean_param(name)
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(f'Fecha invalida: {name}.') from error

    return FiltrosDashboard(
        fecha_desde=parse_date('fecha_desde'),
        fecha_hasta=parse_date('fecha_hasta'),
        sede=clean_param('sede'),
        institucion=clean_param('institucion'),
        rol=clean_param('rol'),
        estado_viaje=clean_param('estado_viaje'),
        zona_horaria=clean_param('zona_horaria', 'America/Santiago'),
    )


def _contexto_filtros(filtros):
    values = asdict(filtros)
    for key in ('fecha_desde', 'fecha_hasta'):
        if values[key]:
            values[key] = values[key].isoformat()
    return values


def generar_token_seguro(usuario, tipo, minutos_validez):
    TokenUsuario.objects.filter(
        usuario=usuario,
        tipo=tipo,
        usado=False,
    ).update(usado=True)

    while True:
        token_plano = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(token_plano.encode('utf-8')).hexdigest()
        try:
            TokenUsuario.objects.create(
                usuario=usuario,
                token=token_hash,
                tipo=tipo,
                expira=timezone.now() + timedelta(minutes=minutos_validez),
            )
            return token_plano
        except IntegrityError:
            continue


def obtener_token_valido(token_plano, tipo):
    token_hash = hashlib.sha256(token_plano.encode('utf-8')).hexdigest()
    return TokenUsuario.objects.filter(
        token=token_hash,
        tipo=tipo,
        usado=False,
        expira__gt=timezone.now(),
    ).first()


def consumir_token_seguro(token_plano, tipo):
    token_hash = hashlib.sha256(token_plano.encode('utf-8')).hexdigest()
    with transaction.atomic():
        token_usuario = TokenUsuario.objects.select_for_update().filter(
            token=token_hash,
            tipo=tipo,
            usado=False,
            expira__gt=timezone.now(),
        ).first()
        if token_usuario is None:
            return None
        token_usuario.usado = True
        token_usuario.save(update_fields=['usado'])
        return token_usuario.usuario


def enviar_correo_institucional(usuario, asunto, mensaje, url_enlace):
    mensaje_completo = f'{mensaje}\n\nAccede desde este enlace:\n{url_enlace}'
    mensaje_html = (
        f'<p>{html.escape(mensaje)}</p>'
        f'<p><a href="{html.escape(url_enlace, quote=True)}">'
        'Acceder de forma segura</a></p>'
    )
    correo = EmailMultiAlternatives(
        subject=asunto,
        body=mensaje_completo,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[usuario.email],
    )
    correo.attach_alternative(mensaje_html, 'text/html')
    correo.send(fail_silently=False)

#Función que permite el inicio de sesión de un usuario, obteniendo el token de la sesión

def InicioDeSesion(request):
    if request.method == 'POST':
        tipo_usuario = request.POST.get('tipo_usuario')
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''

        if not username or not password:
            return JsonResponse({
                'success': False,
                'message': 'Debes ingresar usuario y contraseña.',
            }, status=400)

        if tipo_usuario not in ('Conductor', 'Pasajero'):
            return JsonResponse({
                'success': False,
                'message': 'Selecciona si ingresarás como pasajero o conductor.',
            }, status=400)
        
        usuario = Usuario.objects.filter(username=username).first()
        if usuario is None:
            registrador.warning(
                'Intento de inicio de sesion fallido: usuario no registrado '
                '(%s)',
                username,
            )
            return JsonResponse({
                'success': False,
                'message': 'El usuario no está registrado.',
            }, status=401)

        if not usuario.is_active:
            registrador.warning(
                'Intento de inicio de sesion en cuenta inactiva (%s)',
                username,
            )
            return JsonResponse({
                'success': False,
                'message': 'Debes verificar tu correo institucional antes de iniciar sesión.',
            }, status=403)

        if not usuario.check_password(password):
            registrador.warning(
                'Intento de inicio de sesion fallido: credenciales invalidas '
                '(%s)',
                username,
            )
            return JsonResponse({
                'success': False,
                'message': 'La contraseña es incorrecta.',
            }, status=401)

        login(request, usuario)
        return JsonResponse({'success': True, 'tipo_usuario': tipo_usuario})
    else:
        carreras = [
            "Analista Programador",
            "Ingeniería en Informática",
            "Ingeniería en Ciberseguridad",
            "Ingeniería en Automatización",
            "Ingeniería en Administración"
        ]
        sedes = [
            "San Pedro de la Paz",
            "Concepción-Talcahuano",
            "Chillán",
            "Los Ángeles",
            "Temuco"
        ]
        csrf_token = get_token(request)
        return render(
            request,
            'VistaInicioDeSesion.html',
            {
                'csrf_token': csrf_token,
                'sedes': sedes,
                'carreras': carreras,
            },
        )


# Función que permite registrar un viaje obteniendo el token de la sesión
# y validando los datos ingresados
@login_required
def RegistrarViaje(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        origen = request.POST.get('origen')
        destino = request.POST.get('destino')
        hora = request.POST.get('hora')
        cupos = request.POST.get('cupos')

        conductor_id = request.user.id

        if not conductor_id:
            return render(
                request,
                'VistaConductor.html',
                {'error': 'Conductor no identificado'},
            )

        try:
            conductor = Usuario.objects.get(id=conductor_id)
        except Usuario.DoesNotExist:
            return render(
                request,
                'VistaConductor.html',
                {'error': 'Conductor no encontrado'},
            )

        if int(cupos) < 1 or int(cupos) > 8:
            return render(
                request,
                'VistaConductor.html',
                {'error': 'El número de cupos debe estar entre 1 y 8'},
            )

        try:
            viaje = Viaje.objects.create(
                origen=origen,
                destino=destino,
                hora=str(hora),
                cupos=cupos,
                conductor_id=conductor.id,
            )
            registrar_evento_viaje(
                viaje,
                RegistroEventoViaje.EVENTO_CREACION,
                actor=conductor,
                origen=origen,
                destino=destino,
                cupos=int(cupos),
            )

            destinatarios = (
                Usuario.objects.filter(is_active=True, sede=conductor.sede)
                .exclude(id=conductor.id)
            )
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
                    prioridad='media',
                )
                for destinatario in destinatarios
            ]
            if nuevas_alertas:
                Alerta.objects.bulk_create(nuevas_alertas, batch_size=500)

            return redirect(vista_destinos)
        except IntegrityError as error_bd:
            registrador.error("Error al registrar el viaje: %s", error_bd)
            return render(
                request,
                'VistaConductor.html',
                {'error': 'Error al registrar el viaje'},
            )

    return render(request, 'VistaConductor.html')


# Función que permite el registro de un usuario en el sistema
def RegistrarUsuario(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        nombre_completo = request.POST.get('nombre_completo')
        email = (request.POST.get('email') or '').strip().lower()
        carrera = request.POST.get('carrera')
        sede = request.POST.get('sede')
        password = request.POST.get('password')
        confirmar_password = request.POST.get('password2')

        es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        if not email.endswith('@inacapmail.cl'):
            mensaje_error = 'El correo electrónico debe ser de INACAP.cl'
        elif Usuario.objects.filter(email=email).exists():
            mensaje_error = 'El correo electrónico ya está registrado'
        elif password != confirmar_password:
            mensaje_error = 'Las contraseñas no coinciden'
        elif Usuario.objects.filter(username=username).exists():
            mensaje_error = 'El nombre de usuario ya está registrado'
        else:
            try:
                validar_nombre_completo(nombre_completo or '')
                mensaje_error = None
            except ValidationError as exc:
                mensaje_error = exc.message

        if mensaje_error:
            if es_ajax:
                return JsonResponse({'success': False, 'message': mensaje_error})
            return render(request, 'VistaInicioDeSesion.html', {'error': mensaje_error})

        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    username=username,
                    nombre_completo=nombre_completo,
                    email=email,
                    password=password,
                    carrera=carrera,
                    sede=sede,
                    is_active=False,
                )
                token_plano = generar_token_seguro(
                    usuario,
                    TokenUsuario.TIPO_ACTIVACION,
                    settings.TIEMPO_TOKEN_ACTIVACION_MINUTOS,
                )
                url_activacion = request.build_absolute_uri(
                    reverse('activar_cuenta', args=[token_plano])
                )
                enviar_correo_institucional(
                    usuario,
                    'Activa tu cuenta de InRuta',
                    'Confirma tu identidad institucional para activar tu cuenta.',
                    url_activacion,
                )
        except Exception:
            registrador.exception('Error al registrar usuario o enviar correo')
            mensaje_error = 'No fue posible completar el registro. Inténtalo nuevamente.'
            if es_ajax:
                return JsonResponse({'success': False, 'message': mensaje_error}, status=500)
            return render(request, 'VistaInicioDeSesion.html', {'error': mensaje_error})

        if es_ajax:
            return JsonResponse({
                'success': True,
                'message': 'Registro exitoso. Revisa tu correo institucional para activar la cuenta.',
            })
        return redirect('VistaInicioDeSesion')

    # Si no es POST, devolvemos la vista con los datos necesarios para el formulario
    carreras = [
        "Analista Programador",
        "Ingeniería en Informática",
        "Ingeniería en Ciberseguridad",
        "Ingeniería en Automatización",
        "Ingeniería en Administración"
    ]
    sedes = [
        "San Pedro de la Paz",
        "Concepción-Talcahuano",
        "Chillán",
        "Los Ángeles",
        "Temuco"
    ]
    csrf_token = get_token(request)
    return render(request, 'VistaInicioDeSesion.html', {'csrf_token': csrf_token, 'sedes': sedes, 'carreras': carreras})


def activar_cuenta(request, token):
    if request.method != 'GET':
        return JsonResponse({'success': False, 'message': 'Método no permitido'}, status=405)

    usuario = consumir_token_seguro(token, TokenUsuario.TIPO_ACTIVACION)
    if usuario is None:
        return JsonResponse({
            'success': False,
            'message': 'El enlace de activación no es válido o ya expiró.',
        }, status=400)

    usuario.is_active = True
    usuario.save(update_fields=['is_active'])
    return JsonResponse({
        'success': True,
        'message': 'Cuenta activada correctamente. Ya puedes iniciar sesión.',
    })


def solicitar_recuperacion(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Método no permitido'}, status=405)

    email = (request.POST.get('email') or '').strip().lower()
    usuario = Usuario.objects.filter(email=email, is_active=True).first()

    if usuario is not None and email.endswith('@inacapmail.cl'):
        token_plano = generar_token_seguro(
            usuario,
            TokenUsuario.TIPO_RECUPERACION,
            settings.TIEMPO_TOKEN_RECUPERACION_MINUTOS,
        )
        url_recuperacion = request.build_absolute_uri(
            reverse('restablecer_contrasena', args=[token_plano])
        )
        enviar_correo_institucional(
            usuario,
            'Recupera tu contraseña de InRuta',
            'Hemos recibido una solicitud para cambiar tu contraseña.',
            url_recuperacion,
        )

    return JsonResponse({
        'success': True,
        'message': 'Si el correo está registrado, recibirás un enlace para continuar.',
    })


def pagina_no_encontrada(request, exception=None, ruta_inexistente=None):
    return render(request, '404.html', status=404)


def RestablecerContraseña(request, token):
    token_usuario = obtener_token_valido(token, TokenUsuario.TIPO_RECUPERACION)
    if token_usuario is None:
        return JsonResponse({
            'success': False,
            'message': 'El enlace de recuperación no es válido o ya expiró.',
        }, status=400)

    if request.method == 'GET':
        return render(request, 'VistaRecuperacionContraseña.html', {'token': token})

    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Método no permitido'}, status=405)

    nueva_contrasena = request.POST.get('password_nueva') or ''
    confirmar_contrasena = request.POST.get('confirmar_password') or ''
    if nueva_contrasena != confirmar_contrasena:
        return JsonResponse({'success': False, 'message': 'Las contraseñas no coinciden'})

    try:
        validate_password(nueva_contrasena, token_usuario.usuario)
    except ValidationError as error:
        return JsonResponse({'success': False, 'message': ' '.join(error.messages)})

    usuario = consumir_token_seguro(token, TokenUsuario.TIPO_RECUPERACION)
    if usuario is None:
        return JsonResponse({
            'success': False,
            'message': 'El enlace de recuperación ya fue utilizado.',
        }, status=400)

    usuario.set_password(nueva_contrasena)
    usuario.save(update_fields=['password'])
    return JsonResponse({
        'success': True,
        'message': 'Contraseña actualizada correctamente.',
    })


@login_required
def CerrarSesion(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        logout(request)
        return redirect('VistaInicioDeSesion')
    return redirect('VistaInicioDeSesion')
    
#Función que permite eliminar una cuenta
@login_required
def EliminarCuenta(request):
    if request.method == 'POST':
        user = request.user
        password = request.POST['password']

        if not check_password(password, user.password):
            return JsonResponse({'success': False, 'message': 'Contraseña incorrecta'})

        user.delete()
        logout(request)
        return JsonResponse({'success': True, 'message': 'Cuenta eliminada exitosamente'})
    else:
        return JsonResponse({'success': False, 'message': 'Método no permitido'}, status=405)

#Función que permite editar un usuario
@login_required
def editar_usuario_conductor(request):
    if request.method == 'POST':
        user = request.user
        username = request.POST.get('username')
        carrera = request.POST.get('carrera')
        sede = request.POST.get('sede')
        patente = request.POST.get('patente')
        vehiculo = request.POST.get('vehiculo')
        telefono = request.POST.get('telefono')

        if username:
            user.username = username
        if carrera:
            user.carrera = carrera
        if sede:
            user.sede = sede
        if patente:
            user.patente = patente
        if vehiculo:
            user.vehiculo = vehiculo
        if telefono:
            user.telefono = telefono

        user.save()
        return redirect('perfilUsuarioConductor')
    return render(request, 'VistaPerfilUsuarioConductor.html')

#Función que permite editar un usuario pasajero
@login_required
def editar_usuario_pasajero(request):
    if request.method == 'POST':
        user = request.user
        username = request.POST.get('username')
        carrera = request.POST.get('carrera')
        sede = request.POST.get('sede')
        telefono = request.POST.get('telefono')

        if username:
            user.username = username
        if carrera:
            user.carrera = carrera
        if sede:
            user.sede = sede
        if telefono:
            user.telefono = telefono
        user.save()
        return redirect('perfilUsuarioPasajero')
    return render(request, 'VistaPerfilUsuarioPasajero.html')

#Función que permite cambiar la contraseña del usuario
@login_required
def CambiarContraseña(request):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Método no permitido'}, status=405)

    usuario = request.user
    try:
        token_plano = generar_token_seguro(
            usuario,
            TokenUsuario.TIPO_RECUPERACION,
            settings.TIEMPO_TOKEN_RECUPERACION_MINUTOS,
        )
        url_cambio = request.build_absolute_uri(
            reverse('restablecer_contrasena', args=[token_plano])
        )
        enviar_correo_institucional(
            usuario,
            'Autoriza el cambio de contraseña de InRuta',
            'Confirma el cambio de tus credenciales desde este correo.',
            url_cambio,
        )
    except Exception:
        registrador.exception('Error al enviar correo de cambio de contraseña')
        return JsonResponse({
            'success': False,
            'message': 'No fue posible enviar el correo de autorización.',
        }, status=500)

    return JsonResponse({
        'success': True,
        'message': 'Revisa tu correo institucional para autorizar el cambio.',
    })

# Función que permite a un pasajero reservar cupo de forma atómica y segura
@login_required
def reservar_viaje(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    punto_bajada = request.POST.get('punto_bajada', '').strip() or None
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        servicios_viaje.reservar_cupo(viaje_id, request.user, punto_bajada=punto_bajada)
        mensaje_exito = "¡Cupo reservado con éxito!"
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje_exito})
        messages.success(request, mensaje_exito)
    except ValidationError as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    except Exception:
        registrador.exception(
            'Error inesperado al reservar viaje %s', viaje_id
        )
        mensaje_error = "Ocurrió un error al procesar la reserva. Inténtalo nuevamente."
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=500)
        messages.error(request, mensaje_error)
    return redirect('homePasajero')


# Función que permite a un pasajero cancelar su reserva con auditoría
@login_required
def cancelar_reserva(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    motivo = request.POST.get('motivo', 'Cancelación voluntaria por el pasajero').strip()
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        viaje, fue_penalizado = servicios_viaje.cancelar_reserva_pasajero(
            viaje_id, request.user, motivo=motivo
        )
        if fue_penalizado:
            mensaje = "Tu reserva fue cancelada. Ten presente que aplicó penalización por cancelación tardía."
        else:
            mensaje = "Tu reserva fue cancelada exitosamente."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'penalizado': fue_penalizado})
        if fue_penalizado:
            messages.warning(request, mensaje)
        else:
            messages.success(request, mensaje)
    except ValidationError as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('homePasajero')


# Función que permite al conductor cancelar un viaje (sin borrarlo de la base de datos)
@login_required
def eliminar_viaje(request, viaje_id):
    """
    Cancela un viaje del conductor manteniendo la trazabilidad histórica
    (reemplaza el viaje.delete() destructivo anterior).
    """
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    motivo = request.POST.get('motivo', 'Cancelado por el conductor').strip()
    detalles = request.POST.get('detalles', '').strip()
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        viaje, fue_penalizado = servicios_viaje.cancelar_viaje_conductor(
            viaje_id, request.user, motivo=motivo, detalles=detalles
        )
        mensaje = "El viaje ha sido cancelado y los pasajeros han sido notificados."
        if fue_penalizado:
            mensaje += " Aplica penalización por cancelación con el viaje ya iniciado."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'penalizado': fue_penalizado})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('destinoConductor')

# Vista para que el conductor inicie el viaje en el punto de encuentro
@login_required
def iniciar_viaje_view(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        viaje = servicios_viaje.iniciar_viaje(viaje_id, request.user)
        mensaje = "Viaje iniciado. Se ha notificado a tus pasajeros que estás en el punto de encuentro."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'estado': viaje.estado})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('destinoConductor')

# Vista para que el conductor confirme la salida a carretera / en ruta
@login_required
def partir_viaje_view(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        viaje = servicios_viaje.partir_en_viaje(viaje_id, request.user)
        mensaje = "¡En camino! El viaje ahora figura en ruta hacia el destino."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'estado': viaje.estado})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('destinoConductor')

# Vista para que el conductor finalice el viaje
@login_required
def terminar_viaje_view(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        viaje = servicios_viaje.terminar_viaje(viaje_id, request.user)
        mensaje = "El viaje ha finalizado con éxito. ¡Gracias por compartir tu ruta!"
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'estado': viaje.estado})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('destinoConductor')

# Vista para que el conductor marque la bajada de un pasajero
@login_required
def marcar_descenso_view(request, viaje_id, pasajero_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        reserva = servicios_viaje.marcar_pasajero_descendido(viaje_id, request.user, pasajero_id)
        mensaje = f"Se registró la bajada de {reserva.pasajero.nombre_completo}."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'estado_reserva': reserva.estado})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('destinoConductor')

# Vista para que el conductor acepte una solicitud de reserva
@login_required
def aceptar_reserva_view(request, viaje_id, pasajero_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        reserva = servicios_viaje.aceptar_solicitud_reserva(viaje_id, request.user, pasajero_id)
        mensaje = f"Has aceptado a {reserva.pasajero.nombre_completo} en tu viaje."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'pasajero_id': pasajero_id})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('viaje_activo_conductor', viaje_id=viaje_id)


# Vista para que el conductor rechace una solicitud de reserva
@login_required
def rechazar_reserva_view(request, viaje_id, pasajero_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    motivo = request.POST.get('motivo', 'Cupo no disponible').strip()
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        reserva = servicios_viaje.rechazar_solicitud_reserva(viaje_id, request.user, pasajero_id, motivo=motivo)
        mensaje = f"Has rechazado la solicitud de {reserva.pasajero.nombre_completo}. El cupo ha sido liberado."
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'pasajero_id': pasajero_id})
        messages.success(request, mensaje)
    except (ValidationError, PermissionDenied) as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('viaje_activo_conductor', viaje_id=viaje_id)

# Vista para que el pasajero confirme su llegada
@login_required
def confirmar_llegada_view(request, viaje_id):
    if request.method != 'POST':
        return HttpResponseBadRequest("Método no permitido.")
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        reserva = servicios_viaje.confirmar_llegada_pasajero(viaje_id, request.user)
        mensaje = "¡Has confirmado tu llegada conforme!"
        if es_ajax:
            return JsonResponse({'success': True, 'message': mensaje, 'estado_reserva': reserva.estado})
        messages.success(request, mensaje)
    except ValidationError as error:
        mensaje_error = error.message if hasattr(error, 'message') else str(error)
        if es_ajax:
            return JsonResponse({'success': False, 'message': mensaje_error}, status=400)
        messages.error(request, mensaje_error)
    return redirect('homePasajero')

#Función que permite al conductor modificar un viaje
@login_required
def modificar_viaje(request, viaje_id):
    viaje = get_object_or_404(Viaje, id=viaje_id, conductor=request.user)
    if request.method == 'POST':
        viaje.origen = request.POST.get('origen', viaje.origen)
        viaje.destino = request.POST.get('destino', viaje.destino)
        viaje.hora = request.POST.get('hora', viaje.hora)
        viaje.cupos = request.POST.get('cupos', viaje.cupos)
        viaje.save()
        registrar_evento_viaje(
            viaje, RegistroEventoViaje.EVENTO_MODIFICACION,
            actor=request.user,
        )
        return redirect('destinoConductor')
    return render(request, 'VistaModificarViaje.html', {'viaje': viaje})

#Path que renderiza la vista de registro
def registro(request):
    return render(request, 'VistaInicioDeSesion.html')

#Path que renderiza la vista de inicio de sesión
def vista_login(request):
    carreras = [
        "Analista Programador",
        "Ingeniería en Informática",
        "Ingeniería en Ciberseguridad",
        "Ingeniería en Automatización",
        "Ingeniería en Administración"
    ]
    sedes = [
        "San Pedro de la Paz",
        "Concepción-Talcahuano",
        "Chillán",
        "Los Ángeles",
        "Temuco"
    ]
    csrf_token = get_token(request)
    return render(request, '' \
    'VistaInicioDeSesion.html', {
        'csrf_token': csrf_token,
        'sedes': sedes,
        'carreras': carreras
    })
    

#Path que renderiza la vista del home conductor
@login_required
def homeConductor(request):
    estacionamientos_por_sede = {
        "San Pedro de la Paz": ["Estacionamiento Torre A", "Estacionamiento Torre B"],
        "Concepción-Talcahuano": ["Estacionamiento Principal"],
        "Chillán": ["Estacionamiento Principal"],
        "Los Ángeles": ["Estacionamiento Principal"],
        "Temuco": ["Estacionamiento Principal"]
    }
    sede_usuario = request.user.sede
    estacionamientos = estacionamientos_por_sede.get(sede_usuario, ["Estacionamiento Principal"])
    return render(request, 'VistaConductor.html', {
        'estacionamientos': estacionamientos,
        # ...otros context...
    })


# Path que renderiza la vista del home pasajero y buscador de viajes
@login_required
def homePasajero(request: HttpRequest) -> HttpResponse:
    query = request.GET.get('q')
    error = None
    nohayviajes = None
    if query:
        viajes = Viaje.objects.select_related('conductor').filter(
            Q(destino__icontains=query) | Q(origen__icontains=query),
            activo=True,
        )
        if not viajes:
            error = 'No se encontraron viajes'
    else:
        viajes = Viaje.objects.select_related('conductor').filter(activo=True)
        if not viajes:
            nohayviajes = 'Estamos a la espera de nuevos viajes'

    # Mapeo de reservas activas del usuario
    # (excluyendo canceladas y rechazadas)
    reservas_qs = (
        ReservaViaje.objects.filter(pasajero=request.user)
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
        v.mi_reserva = reservas_usuario.get(v.id)
    return render(
        request,
        'VistaPasajero.html',
        {
            'viajes': viajes,
            'error': error,
            'nohayviajes': nohayviajes,
        },
    )


# Path que renderiza la vista de perfil de usuario conductor
@login_required
def perfil_usuario_conductor(request):
    usuario = request.user
    return render(request, 'VistaPerfilUsuarioConductor.html', {'usuario': usuario})

#Path que renderiza la vista de perfil de usuario pasajero
@login_required
def perfil_usuario_pasajero(request):
    usuario = request.user
    return render(request, 'VistaPerfilUsuarioPasajero.html', {'usuario': usuario})

#Path que renderiza la vista de perfil de vehículo
@login_required
def perfil_vehiculo(request):
    return render(request, 'VistaPerfilVehiculo.html')

#Path que renderiza la vista de destinos, además de obtener los viajes asociados a los conductores y mostrarlos
@login_required
def vista_destinos(request):
    conductor = request.user
    viajes = Viaje.objects.filter(conductor=conductor)
    nohayviajes = None  # Inicializa la variable error
    error = None
    if not viajes:
        nohayviajes = 'En este momento no tienes ningún viaje registrado'
        
    return render(request, 'VistaDestinosConductor.html', {'viajes': viajes, 'nohayviajes': nohayviajes})


@login_required
def ver_alertas(request: HttpRequest) -> JsonResponse:
    alertas_usuario = Alerta.objects.filter(usuario=request.user)
    no_leidas_count = alertas_usuario.filter(leida=False).count()
    alertas = list(
        alertas_usuario.order_by('-fecha_creacion')[:LIMITE_ALERTAS_PANEL]
    )
    alertas_data = [
        {
            'id': alerta.id,
            'titulo': alerta.titulo,
            'mensaje': alerta.mensaje,
            'fecha_creacion': alerta.fecha_creacion.strftime(
                '%Y-%m-%d %H:%M:%S'
            ),
            'leida': alerta.leida,
            'tipo': alerta.tipo,
        }
        for alerta in alertas
    ]
    ids_no_leidas = [alerta.id for alerta in alertas if not alerta.leida]
    if ids_no_leidas:
        Alerta.objects.filter(id__in=ids_no_leidas).update(leida=True)
    return JsonResponse(
        {'alertas': alertas_data, 'no_leidas_count': no_leidas_count}
    )


@login_required
def contar_alertas_no_leidas(request):
    alertas_no_leidas_count = Alerta.objects.filter(usuario=request.user, leida=False).count()
    return JsonResponse({'no_leidas_count': alertas_no_leidas_count})

# Vista principal del viaje en curso para el Conductor
@login_required
def vista_viaje_activo_conductor(request, viaje_id):
    viaje = get_object_or_404(
        Viaje.objects.select_related('conductor'),
        id=viaje_id,
        conductor=request.user,
    )
    reservas = viaje.reservas_detalle.select_related('pasajero').all()
    solicitudes_pendientes = reservas.filter(
        estado=ReservaViaje.Estado.PENDIENTE
    )
    pasajeros_confirmados = reservas.filter(
        estado__in=[
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
            ReservaViaje.Estado.DESCENDIDO,
            ReservaViaje.Estado.CONFIRMADO,
        ]
    )
    pasajeros_count = pasajeros_confirmados.filter(
        estado__in=[
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
        ]
    ).count()
    return render(request, 'VistaViajeActivoConductor.html', {
        'viaje': viaje,
        'reservas': reservas,
        'solicitudes_pendientes': solicitudes_pendientes,
        'pasajeros_confirmados': pasajeros_confirmados,
        'pasajeros_count': pasajeros_count,
    })

# Vista de seguimiento del viaje para el Pasajero
@login_required
def vista_seguimiento_pasajero(request, viaje_id):
    viaje = get_object_or_404(
        Viaje.objects.select_related('conductor'), id=viaje_id
    )

    # Validar que tenga reserva confirmada
    reserva = viaje.reservas_detalle.filter(
        pasajero=request.user,
        estado__in=[
            ReservaViaje.Estado.RESERVADO,
            ReservaViaje.Estado.A_BORDO,
            ReservaViaje.Estado.DESCENDIDO,
            ReservaViaje.Estado.CONFIRMADO,
        ],
    ).first()
    if not reserva and request.user != viaje.conductor:
        return HttpResponseForbidden("No tienes una reserva confirmada en este viaje.")
    patente_original = viaje.conductor.patente or "Sin Patente"
    if len(patente_original) >= 4:
        patente_ofuscada = f"{patente_original[:2]} • • {patente_original[-2:]}"
    else:
        patente_ofuscada = patente_original
    return render(request, 'VistaSeguimientoViajePasajero.html', {
        'viaje': viaje,
        'reserva': reserva,
        'conductor': viaje.conductor,
        'patente_ofuscada': patente_ofuscada,
        'patente_real': patente_original,
    })

# Vista unificada del historial de viajes (como conductor y como pasajero)
@login_required
def historial_viajes(request):
    usuario = request.user
    
    # 1. Viajes como conductor
    viajes_conductor = Viaje.objects.filter(conductor=usuario).order_by('-fecha', '-creado_en')
    
    # 2. Reservas como pasajero
    reservas_pasajero = ReservaViaje.objects.filter(pasajero=usuario).select_related('viaje', 'viaje__conductor').order_by('-creado_en')
    # Clasificación por pestañas
    activos_conductor = viajes_conductor.filter(estado__in=['iniciado', 'en_viaje'])
    activos_pasajero = reservas_pasajero.filter(viaje__estado__in=['iniciado', 'en_viaje'], estado__in=['reservado', 'a_bordo', 'descendido'])
    proximos_conductor = viajes_conductor.filter(estado='programado')
    proximos_pasajero = reservas_pasajero.filter(viaje__estado='programado', estado='reservado')
    terminados_conductor = viajes_conductor.filter(estado='terminado')
    terminados_pasajero = reservas_pasajero.filter(viaje__estado='terminado')
    cancelados_conductor = viajes_conductor.filter(estado='cancelado')
    cancelados_pasajero = reservas_pasajero.filter(Q(viaje__estado='cancelado') | Q(estado='cancelado'))
    return render(request, 'VistaHistorialViajes.html', {
        'activos_conductor': activos_conductor,
        'activos_pasajero': activos_pasajero,
        'proximos_conductor': proximos_conductor,
        'proximos_pasajero': proximos_pasajero,
        'terminados_conductor': terminados_conductor,
        'terminados_pasajero': terminados_pasajero,
        'cancelados_conductor': cancelados_conductor,
        'cancelados_pasajero': cancelados_pasajero,
        'total_activos': activos_conductor.count() + activos_pasajero.count(),
        'total_proximos': proximos_conductor.count() + proximos_pasajero.count(),
        'total_terminados': terminados_conductor.count() + terminados_pasajero.count(),
        'total_cancelados': cancelados_conductor.count() + cancelados_pasajero.count(),
    })

@require_http_methods(['GET', 'POST'])
def admin_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('admin_dashboard')

    error = None
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        usuario = authenticate(request, username=username, password=password)

        if usuario is None or not usuario.is_staff:
            registrador.warning(
                'Intento de inicio de sesion administrativo fallido (%s)',
                username,
            )
            error = 'Credenciales invalidas o cuenta sin permisos administrativos.'
        else:
            login(request, usuario)
            return redirect('admin_dashboard')

    return render(request, 'admin_login.html', {'error': error})


@require_POST
def admin_logout(request):
    logout(request)
    return redirect('admin_login')


@admin_required
@require_GET
def admin_dashboard(request):
    try:
        filtros = _filtros_dashboard(request.GET)
        dashboard = ServicioDashboard.obtener_metricas(filtros)
    except (NotImplementedError, ValueError) as error:
        return render(request, 'admin_dashboard.html', {
            'error': str(error),
            'filtros': request.GET,
            'sedes': [],
            'instituciones': [],
        }, status=400)

    return render(request, 'admin_dashboard.html', {
        'dashboard': dashboard,
        'impacto_institucional': ServicioImpactoInstitucional.obtener_indicadores(filtros),
        'filtros': _contexto_filtros(filtros),
        'sedes': Usuario.objects.values_list('sede', flat=True).distinct().order_by('sede'),
        'instituciones': [],
    })


@admin_required
@require_GET
def admin_report_preview(request):
    try:
        filtros = _filtros_dashboard(request.GET)
        preview = previsualizar_reporte(filtros, request.user)
    except (NotImplementedError, ValueError) as error:
        return render(request, 'report_preview.html', {
            'error': str(error),
            'filtros': request.GET,
            'sedes': [],
            'instituciones': [],
        }, status=400)

    return render(request, 'report_preview.html', {
        'preview': preview,
        'filtros': _contexto_filtros(filtros),
        'sedes': Usuario.objects.values_list('sede', flat=True).distinct().order_by('sede'),
        'instituciones': [],
        'export_url': reverse('admin_report_export'),
    })


@admin_required
@require_GET
def admin_report_export(request):
    try:
        filtros = _filtros_dashboard(request.GET)
        formato = request.GET.get('formato', '')
        proposito = request.GET.get('proposito', '').strip()
        if not proposito or len(proposito) > 255:
            raise ValueError('El proposito es obligatorio y debe tener hasta 255 caracteres.')
        return exportar_reporte(filtros, request.user, proposito, formato)
    except (NotImplementedError, ValueError) as error:
        return HttpResponseBadRequest(str(error))


@admin_required
@require_GET
def admin_export_history(request):
    exportaciones = HistorialExportacion.objects.select_related('administrador').all()
    return render(request, 'export_history.html', {
        'exportaciones': exportaciones,
    })


@admin_required
@require_GET
def admin_ranking(request):
    try:
        ranking = obtener_ranking(sede=request.GET.get('sede') or None)
    except ValueError as error:
        return HttpResponseBadRequest(str(error))

    return render(request, 'ranking_colaboradores.html', {
        'ranking': ranking,
        'recompensas': Recompensa.objects.filter(activa=True),
        'min_evaluaciones': 3,
        'assign_reward_url': reverse('admin_assign_reward'),
    })


@admin_required
@require_POST
def admin_assign_reward(request):
    if not request.user.is_superuser and not request.user.has_perm('usuarios.otorgar_recompensas'):
        return HttpResponseForbidden('No tienes permiso para otorgar recompensas.')

    try:
        user_id = signing.loads(
            request.POST.get('usuario_token', ''),
            salt='inruta-ranking-user',
        )
        recompensa = Recompensa.objects.get(
            pk=request.POST.get('recompensa_id'),
            activa=True,
        )
    except (signing.BadSignature, Recompensa.DoesNotExist, ValueError, TypeError):
        return HttpResponseBadRequest('La recompensa o el usuario no son validos.')

    candidato = construir_consulta_ranking(
        min_viajes=recompensa.viajes_completados_minimos,
        min_evaluaciones=recompensa.evaluaciones_minimas,
    ).filter(
        evaluado_id=user_id,
        reputacion__gte=recompensa.reputacion_minima,
    ).first()
    if candidato is None:
        return HttpResponseForbidden('El usuario ya no cumple los criterios de elegibilidad.')

    OtorgamientoRecompensa.objects.get_or_create(
        recompensa=recompensa,
        usuario_id=user_id,
        defaults={
            'puntuacion_ranking': candidato['reputacion'],
            'viajes_completados': candidato['viajes_completados'],
            'evaluaciones_validas': candidato['evaluaciones_validas'],
        },
    )
    return redirect('admin_ranking')


