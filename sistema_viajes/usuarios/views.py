from dataclasses import asdict
from datetime import date, timedelta
import hashlib
import html
import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import (
    HttpRequest,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseBase,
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
from .acciones_viaje import ResultadoAccionViaje, ejecutar_accion_viaje
from .constantes import (
    CARRERAS_INSTITUCIONALES,
    ESTACIONAMIENTOS_POR_SEDE,
    ESTACIONAMIENTO_POR_DEFECTO,
    MENSAJE_METODO_NO_PERMITIDO,
    PRIORIDAD_ALERTA_MEDIA,
    SEDES_INSTITUCIONALES,
    es_peticion_ajax,
)
from .decoradores import solo_post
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
from .validators import (
    validar_cupos,
    validar_hora_viaje,
    validar_nombre_completo,
)

registrador = logging.getLogger(__name__)

LIMITE_ALERTAS_PANEL = 25
LIMITE_INTENTOS_USUARIO = 5
LIMITE_INTENTOS_IP = 30
VENTANA_LIMITES_SEGUNDOS = 15 * 60

# Hash ficticio estatico a nivel de modulo para mitigar timing attacks (D1).
HASH_FICTICIO = make_password(None)


def _sanitizar_ip(ip_cruda: str) -> str:
    """Elimina corchetes IPv6 y sufijos de puerto de una direccion IP."""
    ip_limpia = ip_cruda.strip()
    if not ip_limpia:
        return ''
    if '[' in ip_limpia and ']' in ip_limpia:
        inicio = ip_limpia.find('[')
        fin = ip_limpia.find(']')
        return ip_limpia[inicio + 1:fin].strip()
    if ip_limpia.count(':') == 1:
        return ip_limpia.split(':')[0].strip()
    return ip_limpia.replace('[', '').replace(']', '').strip()


def obtener_ip_cliente(request: HttpRequest) -> str:
    """Extrae la IP del cliente considerando proxies confiables (C8)."""
    n_proxies = getattr(settings, 'NUMERO_PROXIES_CONFIABLES', 0)
    remote_addr = request.META.get('REMOTE_ADDR', '')

    if n_proxies > 0:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if x_forwarded_for:
            entradas = [
                parte.strip()
                for parte in x_forwarded_for.split(',')
                if parte.strip()
            ]
            if len(entradas) >= n_proxies:
                return _sanitizar_ip(entradas[-n_proxies])

    return _sanitizar_ip(remote_addr)


def _clave_limite_ip(accion: str, ip: str) -> str:
    """Construye la clave de cache para limites por direccion IP."""
    return f'ratelimit:{accion}:ip:{ip}'


def _clave_limite_identificador(accion: str, identificador: str) -> str:
    """Construye la clave de cache para limites por usuario o correo."""
    limpio = identificador.strip().lower()
    return f'ratelimit:{accion}:id:{limpio}'


def supera_limite(
    accion: str, ip: str, identificador: str | None = None
) -> bool:
    """Comprueba si se superan los limites de tasa en la ventana (D2)."""
    if ip:
        intentos_ip = cache.get(_clave_limite_ip(accion, ip), 0)
        if intentos_ip >= LIMITE_INTENTOS_IP:
            return True

    if identificador:
        intentos_id = cache.get(
            _clave_limite_identificador(accion, identificador), 0
        )
        if intentos_id >= LIMITE_INTENTOS_USUARIO:
            return True

    return False


def _incrementar_contador_cache(clave: str, timeout: int) -> None:
    """Incrementa un contador en cache preservando el timeout."""
    if not cache.add(clave, 1, timeout=timeout):
        try:
            cache.incr(clave)
        except ValueError:
            cache.set(clave, 1, timeout=timeout)


def registrar_intento_limite(
    accion: str, ip: str, identificador: str | None = None
) -> None:
    """Registra un intento en cache para la IP e identificador (C8/C9)."""
    if ip:
        _incrementar_contador_cache(
            _clave_limite_ip(accion, ip),
            VENTANA_LIMITES_SEGUNDOS,
        )
    if identificador:
        _incrementar_contador_cache(
            _clave_limite_identificador(accion, identificador),
            VENTANA_LIMITES_SEGUNDOS,
        )


def limpiar_intentos_limite(
    accion: str, identificador: str | None = None
) -> None:
    """Limpia el contador de intentos del identificador tras exito."""
    if identificador:
        cache.delete(_clave_limite_identificador(accion, identificador))


def _es_administrador_modulo(usuario):
    return usuario.is_authenticated and usuario.is_staff


admin_required = user_passes_test(
    _es_administrador_modulo, login_url='admin_login'
)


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
        zona_horaria=clean_param('zona_horaria', settings.TIME_ZONE),
    )


def _contexto_filtros(filtros):
    values = asdict(filtros)
    for key in ('fecha_desde', 'fecha_hasta'):
        if values[key]:
            values[key] = values[key].isoformat()
    return values


CACHE_TTL_SEDES = 24 * 60 * 60
CACHE_TTL_METRICAS_DASHBOARD = 5 * 60


def _obtener_sedes_cacheadas() -> list[str]:
    """Obtiene sedes unicas desde cache o base de datos por 24 horas (D1)."""
    return cache.get_or_set(
        'catalogo_sedes_usuarios',
        lambda: list(
            Usuario.objects.values_list('sede', flat=True)
            .distinct()
            .order_by('sede')
        ),
        timeout=CACHE_TTL_SEDES,
    )


def _clave_cache_dashboard(filtros: FiltrosDashboard) -> str:
    """Genera clave de cache determinista para metricas del panel (D1)."""
    componentes = [
        str(filtros.fecha_desde or ''),
        str(filtros.fecha_hasta or ''),
        (filtros.sede or '').strip().lower(),
        (filtros.institucion or '').strip().lower(),
        (filtros.rol or '').strip().lower(),
        (filtros.estado_viaje or '').strip().lower(),
        (filtros.zona_horaria or '').strip(),
    ]
    hash_filtros = hashlib.sha256(
        '|'.join(componentes).encode('utf-8')
    ).hexdigest()
    return f'dashboard_metricas_{hash_filtros}'


def _hash_token(token_plano: str) -> str:
    """Calcula el digest SHA-256 en hexadecimal de un token en texto plano."""
    return hashlib.sha256(token_plano.encode('utf-8')).hexdigest()


def generar_token_seguro(usuario, tipo, minutos_validez):
    TokenUsuario.objects.filter(
        usuario=usuario,
        tipo=tipo,
        usado=False,
    ).update(usado=True)

    while True:
        token_plano = secrets.token_urlsafe(48)
        token_hash = _hash_token(token_plano)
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
    token_hash = _hash_token(token_plano)
    return TokenUsuario.objects.filter(
        token=token_hash,
        tipo=tipo,
        usado=False,
        expira__gt=timezone.now(),
    ).first()


def consumir_token_seguro(token_plano, tipo):
    token_hash = _hash_token(token_plano)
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


def _enviar_enlace_token_institucional(
    request: HttpRequest,
    usuario: Usuario,
    tipo_token: str,
    minutos_validez: int,
    nombre_ruta: str,
    asunto: str,
    mensaje: str,
) -> None:
    """Genera un token seguro, construye su URL absoluta y envia el correo."""
    token_plano = generar_token_seguro(usuario, tipo_token, minutos_validez)
    url_enlace = request.build_absolute_uri(
        reverse(nombre_ruta, args=[token_plano])
    )
    enviar_correo_institucional(usuario, asunto, mensaje, url_enlace)


def _renderizar_vista_inicio_sesion(request: HttpRequest) -> HttpResponse:
    """Renderiza VistaInicioDeSesion.html con token CSRF, sedes y carreras."""
    csrf_token = get_token(request)
    return render(
        request,
        'VistaInicioDeSesion.html',
        {
            'csrf_token': csrf_token,
            'sedes': SEDES_INSTITUCIONALES,
            'carreras': CARRERAS_INSTITUCIONALES,
        },
    )

# Función que permite el inicio de sesión de un usuario con limites (D1/C3)


def InicioDeSesion(request: HttpRequest) -> HttpResponse:
    """Autentica a un usuario verificando limites, rol y credenciales."""
    if request.method == 'POST':
        ip_cliente = obtener_ip_cliente(request)
        tipo_usuario_crudo = request.POST.get('tipo_usuario') or ''
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''

        if not username or not password:
            return JsonResponse({
                'success': False,
                'message': 'Debes ingresar usuario y contraseña.',
            }, status=400)

        tipo_usuario_normalizado = tipo_usuario_crudo.strip().lower()
        if tipo_usuario_normalizado == 'conductor':
            tipo_usuario_respuesta = 'Conductor'
        elif tipo_usuario_normalizado == 'pasajero':
            tipo_usuario_respuesta = 'Pasajero'
        else:
            return JsonResponse({
                'success': False,
                'message': (
                    'Selecciona si ingresarás como pasajero o conductor.'
                ),
            }, status=400)

        if supera_limite('login', ip_cliente, username):
            return JsonResponse({
                'success': False,
                'message': (
                    'Demasiados intentos de inicio de sesión. '
                    'Por favor, inténtalo de nuevo más tarde.'
                ),
            }, status=429)

        usuario = Usuario.objects.filter(username=username).first()
        if usuario is not None:
            usuario_existe = True
            password_correcta = usuario.check_password(password)
        else:
            usuario_existe = False
            check_password(password, HASH_FICTICIO)
            password_correcta = False

        if not password_correcta:
            registrar_intento_limite('login', ip_cliente, username)
            registrador.warning(
                'Intento de inicio de sesion fallido (usuario_existe=%s)',
                usuario_existe,
            )
            return JsonResponse({
                'success': False,
                'message': 'Usuario o contraseña incorrectos.',
            }, status=401)

        if not usuario.is_active:
            registrador.warning(
                'Intento de inicio de sesion en cuenta inactiva '
                '(usuario_existe=%s)',
                usuario_existe,
            )
            return JsonResponse({
                'success': False,
                'message': (
                    'Debes verificar tu correo institucional antes de '
                    'iniciar sesión.'
                ),
            }, status=403)

        limpiar_intentos_limite('login', username)
        login(request, usuario)
        return JsonResponse({
            'success': True,
            'tipo_usuario': tipo_usuario_respuesta,
        })
    else:
        return _renderizar_vista_inicio_sesion(request)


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

        try:
            cupos_int = int(cupos)  # type: ignore[arg-type]
            validar_cupos(cupos_int)
        except (ValueError, TypeError):
            return render(
                request,
                'VistaConductor.html',
                {'error': 'El número de cupos debe estar entre 1 y 8.'},
                status=400,
            )
        except ValidationError as error_cupos:
            return render(
                request,
                'VistaConductor.html',
                {'error': error_cupos.message},
                status=400,
            )

        try:
            hora_valida = validar_hora_viaje(hora)
        except ValidationError as error_hora:
            return render(
                request,
                'VistaConductor.html',
                {'error': error_hora.message},
                status=400,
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
                    hash_deduplicacion=servicios_viaje.generar_hash_alerta(
                        destinatario.id,
                        'nuevo_viaje',
                        viaje.id,
                        momento=ahora,
                    ),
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
def RegistrarUsuario(request: HttpRequest) -> HttpResponse:
    """Registra un nuevo usuario institucional validando datos (D4)."""
    if request.method == 'POST':
        username = request.POST.get('username')
        nombre_completo = request.POST.get('nombre_completo')
        email = (request.POST.get('email') or '').strip().lower()
        carrera = request.POST.get('carrera')
        sede = request.POST.get('sede')
        password = request.POST.get('password')
        confirmar_password = request.POST.get('password2')

        es_ajax = es_peticion_ajax(request)

        if not email.endswith('@inacapmail.cl'):
            mensaje_error = (
                'El correo electrónico debe terminar en @inacapmail.cl'
            )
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
                return JsonResponse({
                    'success': False,
                    'message': mensaje_error,
                })
            return render(
                request,
                'VistaInicioDeSesion.html',
                {'error': mensaje_error},
            )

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
                _enviar_enlace_token_institucional(
                    request,
                    usuario,
                    TokenUsuario.TIPO_ACTIVACION,
                    settings.TIEMPO_TOKEN_ACTIVACION_MINUTOS,
                    'activar_cuenta',
                    'Activa tu cuenta de InRuta',
                    'Confirma tu identidad institucional para activar '
                    'tu cuenta.',
                )
        except Exception:
            registrador.exception('Error al registrar usuario o enviar correo')
            mensaje_error = (
                'No fue posible completar el registro. Inténtalo nuevamente.'
            )
            if es_ajax:
                return JsonResponse(
                    {'success': False, 'message': mensaje_error},
                    status=500,
                )
            return render(
                request,
                'VistaInicioDeSesion.html',
                {'error': mensaje_error},
            )

        if es_ajax:
            return JsonResponse({
                'success': True,
                'message': (
                    'Registro exitoso. Revisa tu correo institucional '
                    'para activar la cuenta.'
                ),
            })
        return redirect('VistaInicioDeSesion')

    # Si no es POST, devolvemos vista con datos de formulario
    return _renderizar_vista_inicio_sesion(request)


def activar_cuenta(request: HttpRequest, token: str) -> HttpResponse:
    """Confirma por GET y activa la cuenta por POST con token (D5)."""
    if request.method == 'GET':
        token_usuario = obtener_token_valido(
            token, TokenUsuario.TIPO_ACTIVACION
        )
        if token_usuario is None:
            return JsonResponse({
                'success': False,
                'message': (
                    'El enlace de activación no es válido o ya expiró.'
                ),
            }, status=400)
        return render(
            request,
            'VistaConfirmarActivacion.html',
            {'token': token, 'usuario': token_usuario.usuario},
        )

    if request.method == 'POST':
        usuario = consumir_token_seguro(token, TokenUsuario.TIPO_ACTIVACION)
        if usuario is None:
            return JsonResponse({
                'success': False,
                'message': (
                    'El enlace de activación no es válido o ya expiró.'
                ),
            }, status=400)

        usuario.is_active = True
        usuario.save(update_fields=['is_active'])
        messages.success(
            request,
            'Cuenta activada correctamente. Ya puedes iniciar sesión.',
        )
        return redirect('VistaInicioDeSesion')

    return JsonResponse(
        {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
        status=405,
    )


def solicitar_recuperacion(request: HttpRequest) -> HttpResponse:
    """Procesa solicitudes de recuperacion con limite de tasa (C9)."""
    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    ip_cliente = obtener_ip_cliente(request)
    email = (request.POST.get('email') or '').strip().lower()

    if supera_limite('recuperacion', ip_cliente, email):
        return JsonResponse({
            'success': False,
            'message': (
                'Demasiadas solicitudes de recuperación. '
                'Por favor, inténtalo de nuevo más tarde.'
            ),
        }, status=429)

    registrar_intento_limite('recuperacion', ip_cliente, email)

    usuario = Usuario.objects.filter(email=email, is_active=True).first()

    if usuario is not None and email.endswith('@inacapmail.cl'):
        _enviar_enlace_token_institucional(
            request,
            usuario,
            TokenUsuario.TIPO_RECUPERACION,
            settings.TIEMPO_TOKEN_RECUPERACION_MINUTOS,
            'restablecer_contrasena',
            'Recupera tu contraseña de InRuta',
            'Hemos recibido una solicitud para cambiar tu contraseña.',
        )

    return JsonResponse({
        'success': True,
        'message': (
            'Si el correo está registrado, recibirás un enlace '
            'para continuar.'
        ),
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
        return JsonResponse({'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO}, status=405)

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


# Función que permite eliminar una cuenta mediante anonimizacion (D6/C7)
@login_required
def EliminarCuenta(request: HttpRequest) -> HttpResponse:
    """Anonimiza y desactiva la cuenta si no posee viajes activos (D6)."""
    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    user = request.user
    password = request.POST.get('password')

    if not password:
        return JsonResponse({
            'success': False,
            'message': 'Debes ingresar tu contraseña para eliminar la cuenta.',
        }, status=400)

    if not check_password(password, user.password):
        return JsonResponse({
            'success': False,
            'message': 'Contraseña incorrecta',
        })

    # Rechazar si tiene viajes como conductor activos o programados (D6/C7)
    if Viaje.objects.filter(
        conductor=user,
        estado__in=['programado', 'iniciado', 'en_viaje'],
    ).exists():
        return JsonResponse({
            'success': False,
            'message': (
                'No puedes eliminar tu cuenta porque tienes viajes '
                'activos o programados como conductor.'
            ),
        })

    # Rechazar si tiene reservas como pasajero activas (D6/C7)
    if ReservaViaje.objects.filter(
        pasajero=user,
        estado__in=['pendiente', 'reservado', 'a_bordo'],
    ).exists():
        return JsonResponse({
            'success': False,
            'message': (
                'No puedes eliminar tu cuenta porque tienes reservas '
                'activas como pasajero.'
            ),
        })

    with transaction.atomic():
        user.is_active = False
        user.first_name = ''
        user.last_name = ''
        user.nombre_completo = ''
        user.carrera = ''
        user.telefono = ''
        user.vehiculo = ''
        user.patente = ''
        user.username = f'eliminado_{user.id}'
        user.email = f'eliminado_{user.id}@inacapmail.cl'
        user.set_unusable_password()
        # Se conserva estrictamente el campo sede (D6)
        user.save()

        # Marcar como usados sus TokenUsuario pendientes
        TokenUsuario.objects.filter(
            usuario=user,
            usado=False,
        ).update(usado=True)

    logout(request)
    return JsonResponse({
        'success': True,
        'message': 'Cuenta eliminada exitosamente',
    })


def _responder_error_perfil(
    request: HttpRequest,
    plantilla: str,
    mensaje_error: str,
) -> HttpResponse:
    """Renderiza plantilla con error 400 y usuario limpio de BD (D8)."""
    usuario_recargado = Usuario.objects.get(pk=request.user.pk)
    return render(
        request,
        plantilla,
        {'usuario': usuario_recargado, 'error': mensaje_error},
        status=400,
    )


def _editar_perfil_usuario(
    request: HttpRequest,
    campos_actualizables: tuple[str, ...],
    ruta_redireccion: str,
    plantilla: str,
) -> HttpResponse:
    """Actualiza en el usuario autenticado los campos no vacios (D8)."""
    if request.method == 'GET':
        return render(request, plantilla, {'usuario': request.user})

    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    user = request.user
    username_original = user.username
    nuevo_username = (request.POST.get('username') or '').strip()

    if nuevo_username:
        validador_username = UnicodeUsernameValidator()
        try:
            validador_username(nuevo_username)
        except ValidationError as err:
            return _responder_error_perfil(
                request,
                plantilla,
                ' '.join(err.messages),
            )

    for campo in campos_actualizables:
        valor = (request.POST.get(campo) or '').strip()
        if valor:
            setattr(user, campo, valor)

    if nuevo_username and nuevo_username != username_original:
        if (
            Usuario.objects.filter(username__iexact=nuevo_username)
            .exclude(id=user.id)
            .exists()
        ):
            return _responder_error_perfil(
                request,
                plantilla,
                'El nombre de usuario ya está registrado',
            )

    try:
        user.save()
    except IntegrityError:
        return _responder_error_perfil(
            request,
            plantilla,
            'El nombre de usuario ya está registrado',
        )

    return redirect(ruta_redireccion)


# Función que permite editar un usuario
@login_required
def editar_usuario_conductor(request: HttpRequest) -> HttpResponse:
    """Actualiza los campos permitidos del perfil de conductor (D8)."""
    campos = (
        'username',
        'carrera',
        'sede',
        'patente',
        'vehiculo',
        'telefono',
    )
    return _editar_perfil_usuario(
        request,
        campos,
        'perfilUsuarioConductor',
        'VistaPerfilUsuarioConductor.html',
    )


# Función que permite editar un usuario pasajero
@login_required
def editar_usuario_pasajero(request: HttpRequest) -> HttpResponse:
    """Actualiza los campos permitidos del perfil de pasajero (D8)."""
    campos = ('username', 'carrera', 'sede', 'telefono')
    return _editar_perfil_usuario(
        request,
        campos,
        'perfilUsuarioPasajero',
        'VistaPerfilUsuarioPasajero.html',
    )


# Función que permite cambiar la contraseña del usuario
@login_required
def CambiarContraseña(request):
    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    usuario = request.user
    try:
        _enviar_enlace_token_institucional(
            request,
            usuario,
            TokenUsuario.TIPO_RECUPERACION,
            settings.TIEMPO_TOKEN_RECUPERACION_MINUTOS,
            'restablecer_contrasena',
            'Autoriza el cambio de contraseña de InRuta',
            'Confirma el cambio de tus credenciales desde este correo.',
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
@solo_post
def reservar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    punto_bajada = request.POST.get('punto_bajada', '').strip() or None

    def _accion() -> ResultadoAccionViaje:
        servicios_viaje.reservar_cupo(
            viaje_id, request.user, punto_bajada=punto_bajada
        )
        return ('¡Cupo reservado con éxito!', {}, False)

    try:
        return ejecutar_accion_viaje(
            request, _accion, 'homePasajero',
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
        return redirect('homePasajero')


# Función que permite a un pasajero cancelar su reserva con auditoría
@login_required
@solo_post
def cancelar_reserva(request: HttpRequest, viaje_id: int) -> HttpResponse:
    motivo = request.POST.get(
        'motivo', 'Cancelación voluntaria por el pasajero'
    ).strip()

    def _accion() -> ResultadoAccionViaje:
        _, fue_penalizado = servicios_viaje.cancelar_reserva_pasajero(
            viaje_id, request.user, motivo=motivo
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
        request, _accion, 'homePasajero',
        excepciones_controladas=(ValidationError,),
    )


# Función que permite al conductor cancelar un viaje (sin borrarlo de la BD)
@login_required
@solo_post
def eliminar_viaje(request: HttpRequest, viaje_id: int) -> HttpResponse:
    """Cancela un viaje del conductor manteniendo la trazabilidad historica."""
    motivo = request.POST.get('motivo', 'Cancelado por el conductor').strip()
    detalles = request.POST.get('detalles', '').strip()

    def _accion() -> ResultadoAccionViaje:
        _, fue_penalizado = servicios_viaje.cancelar_viaje_conductor(
            viaje_id, request.user, motivo=motivo, detalles=detalles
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
        request, _accion, 'destinoConductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


# Vista para que el conductor inicie el viaje en el punto de encuentro
@login_required
@solo_post
def iniciar_viaje_view(request: HttpRequest, viaje_id: int) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.iniciar_viaje(viaje_id, request.user)
        mensaje = (
            'Viaje iniciado. Se ha notificado a tus pasajeros que estás '
            'en el punto de encuentro.'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinoConductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


# Vista para que el conductor confirme la salida a carretera / en ruta
@login_required
@solo_post
def partir_viaje_view(request: HttpRequest, viaje_id: int) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.partir_en_viaje(viaje_id, request.user)
        mensaje = (
            '¡En camino! El viaje ahora figura en ruta hacia el destino.'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinoConductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


# Vista para que el conductor finalice el viaje
@login_required
@solo_post
def terminar_viaje_view(request: HttpRequest, viaje_id: int) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        viaje = servicios_viaje.terminar_viaje(viaje_id, request.user)
        mensaje = (
            'El viaje ha finalizado con éxito. '
            '¡Gracias por compartir tu ruta!'
        )
        return (mensaje, {'estado': viaje.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinoConductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


# Vista para que el conductor marque la bajada de un pasajero
@login_required
@solo_post
def marcar_descenso_view(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.marcar_pasajero_descendido(
            viaje_id, request.user, pasajero_id
        )
        mensaje = (
            f'Se registró la bajada de {reserva.pasajero.nombre_completo}.'
        )
        return (mensaje, {'estado_reserva': reserva.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'destinoConductor',
        excepciones_controladas=(ValidationError, PermissionDenied),
    )


# Vista para que el conductor acepte una solicitud de reserva
@login_required
@solo_post
def aceptar_reserva_view(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.aceptar_solicitud_reserva(
            viaje_id, request.user, pasajero_id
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


# Vista para que el conductor rechace una solicitud de reserva
@login_required
@solo_post
def rechazar_reserva_view(
    request: HttpRequest, viaje_id: int, pasajero_id: int
) -> HttpResponse:
    motivo = request.POST.get('motivo', 'Cupo no disponible').strip()

    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.rechazar_solicitud_reserva(
            viaje_id, request.user, pasajero_id, motivo=motivo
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


# Vista para que el pasajero confirme su llegada
@login_required
@solo_post
def confirmar_llegada_view(
    request: HttpRequest, viaje_id: int
) -> HttpResponse:
    def _accion() -> ResultadoAccionViaje:
        reserva = servicios_viaje.confirmar_llegada_pasajero(
            viaje_id, request.user
        )
        mensaje = '¡Has confirmado tu llegada conforme!'
        return (mensaje, {'estado_reserva': reserva.estado}, False)

    return ejecutar_accion_viaje(
        request, _accion, 'homePasajero',
        excepciones_controladas=(ValidationError,),
    )


# Función que permite al conductor modificar un viaje
@login_required
def modificar_viaje(
    request: HttpRequest, viaje_id: int
) -> HttpResponse:
    """Permite al conductor modificar un viaje en estado programado."""
    viaje = get_object_or_404(Viaje, id=viaje_id, conductor=request.user)

    if viaje.estado != Viaje.ESTADO_PROGRAMADO:
        return render(
            request,
            'VistaModificarViaje.html',
            {
                'viaje': viaje,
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
                .filter(id=viaje_id, conductor=request.user)
                .first()
            )
            if not viaje_bloqueado:
                return render(
                    request,
                    'VistaModificarViaje.html',
                    {'viaje': viaje, 'error': 'Viaje no encontrado.'},
                    status=404,
                )

            if viaje_bloqueado.estado != Viaje.ESTADO_PROGRAMADO:
                return render(
                    request,
                    'VistaModificarViaje.html',
                    {
                        'viaje': viaje_bloqueado,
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
                    'VistaModificarViaje.html',
                    {'viaje': viaje_bloqueado, 'error': err_hora.message},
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
                    'VistaModificarViaje.html',
                    {
                        'viaje': viaje_bloqueado,
                        'error': (
                            'El número de cupos debe ser un número entero '
                            'mayor o igual a 0.'
                        ),
                    },
                    status=400,
                )

            reservas_activas = ReservaViaje.objects.filter(
                viaje=viaje_bloqueado,
                estado__in=[
                    ReservaViaje.Estado.PENDIENTE,
                    ReservaViaje.Estado.RESERVADO,
                    ReservaViaje.Estado.A_BORDO,
                ],
            ).count()

            try:
                validar_cupos(nuevo_cupos + reservas_activas)
            except ValidationError as err_cupos:
                return render(
                    request,
                    'VistaModificarViaje.html',
                    {'viaje': viaje_bloqueado, 'error': err_cupos.message},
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
                actor=request.user,
                origen=origen,
                destino=destino,
                cupos=nuevo_cupos,
            )
            return redirect('destinoConductor')

    return render(request, 'VistaModificarViaje.html', {'viaje': viaje})


# Path que renderiza la vista de registro
def registro(request):
    return render(request, 'VistaInicioDeSesion.html')


# Path que renderiza la vista de inicio de sesion
def vista_login(request: HttpRequest) -> HttpResponse:
    return _renderizar_vista_inicio_sesion(request)


# Path que renderiza la vista del home conductor
@login_required
def homeConductor(request):
    sede_usuario = request.user.sede
    estacionamientos = ESTACIONAMIENTOS_POR_SEDE.get(
        sede_usuario, [ESTACIONAMIENTO_POR_DEFECTO]
    )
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
def historial_viajes(request: HttpRequest) -> HttpResponse:
    """Vista unificada del historial de viajes con evaluacion en memoria."""
    usuario = request.user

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

    return render(request, 'VistaHistorialViajes.html', {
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

@require_http_methods(['GET', 'POST'])
def admin_login(request: HttpRequest) -> HttpResponse:
    """Gestiona el inicio de sesion al panel administrativo con limites."""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('admin_dashboard')

    ip_cliente = obtener_ip_cliente(request)
    error = None

    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''

        if supera_limite('admin_login', ip_cliente, username):
            error = (
                'Demasiados intentos fallidos. '
                'Por favor, intente mas tarde.'
            )
            return render(
                request,
                'admin_login.html',
                {'error': error},
                status=429,
            )

        usuario = authenticate(request, username=username, password=password)

        if usuario is None or not usuario.is_staff:
            usuario_existe = Usuario.objects.filter(username=username).exists()
            registrador.warning(
                'Intento de inicio de sesion administrativo fallido '
                '(usuario_existe=%s)',
                usuario_existe,
            )
            registrar_intento_limite('admin_login', ip_cliente, username)
            error = (
                'Credenciales invalidas o cuenta sin permisos '
                'administrativos.'
            )
        else:
            limpiar_intentos_limite('admin_login', username)
            login(request, usuario)
            return redirect('admin_dashboard')

    return render(request, 'admin_login.html', {'error': error})


@require_POST
def admin_logout(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('admin_login')


@admin_required
@require_GET
def admin_dashboard(request: HttpRequest) -> HttpResponse:
    try:
        filtros = _filtros_dashboard(request.GET)
        clave_cache = _clave_cache_dashboard(filtros)
        dashboard = cache.get_or_set(
            clave_cache,
            lambda: ServicioDashboard.obtener_metricas(filtros),
            timeout=CACHE_TTL_METRICAS_DASHBOARD,
        )
    except (NotImplementedError, ValueError) as error:
        return render(request, 'admin_dashboard.html', {
            'error': str(error),
            'filtros': request.GET,
            'sedes': [],
            'instituciones': [],
        }, status=400)

    return render(request, 'admin_dashboard.html', {
        'dashboard': dashboard,
        'impacto_institucional': (
            ServicioImpactoInstitucional.obtener_indicadores(filtros)
        ),
        'filtros': _contexto_filtros(filtros),
        'sedes': _obtener_sedes_cacheadas(),
        'instituciones': [],
    })


@admin_required
@require_GET
def admin_report_preview(request: HttpRequest) -> HttpResponse:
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
        'sedes': _obtener_sedes_cacheadas(),
        'instituciones': [],
        'export_url': reverse('admin_report_export'),
    })


@admin_required
@require_GET
def admin_report_export(request: HttpRequest) -> HttpResponseBase:
    try:
        filtros = _filtros_dashboard(request.GET)
        formato = request.GET.get('formato', '')
        proposito = request.GET.get('proposito', '').strip()
        if not proposito or len(proposito) > 255:
            raise ValueError(
                'El proposito es obligatorio y debe tener '
                'hasta 255 caracteres.'
            )
        return exportar_reporte(filtros, request.user, proposito, formato)
    except (NotImplementedError, ValueError) as error:
        return HttpResponseBadRequest(str(error))


@admin_required
@require_GET
def admin_export_history(request: HttpRequest) -> HttpResponse:
    exportaciones = (
        HistorialExportacion.objects.select_related('administrador').all()
    )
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
