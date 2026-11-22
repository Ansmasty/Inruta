from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import redirect, render

from nucleo.constantes import (
    CARRERAS_INSTITUCIONALES,
    MENSAJE_METODO_NO_PERMITIDO,
    SEDES_INSTITUCIONALES,
)
from nucleo.http import es_peticion_ajax, obtener_ip_cliente
from viajes.models import ReservaViaje, Viaje

from .limites import (
    limpiar_intentos_limite,
    registrar_intento_limite,
    supera_limite,
)
from .models import TokenUsuario, Usuario
from .tokens import (
    _enviar_enlace_token_institucional,
    consumir_token_seguro,
    obtener_token_valido,
)
from .validadores import validar_nombre_completo

registrador = logging.getLogger('usuarios.cuentas')

# Hash ficticio estatico a nivel de modulo para mitigar timing attacks (D1).
HASH_FICTICIO = make_password(None)


def _renderizar_vista_inicio_sesion(request: HttpRequest) -> HttpResponse:
    """Renderiza VistaInicioDeSesion.html con token CSRF, sedes y carreras."""
    csrf_token = get_token(request)
    return render(
        request,
        'cuentas/inicio_sesion.html',
        {
            'csrf_token': csrf_token,
            'sedes': SEDES_INSTITUCIONALES,
            'carreras': CARRERAS_INSTITUCIONALES,
            'error': None,
        },
    )


def _obtener_usuario_autenticado(request: HttpRequest) -> Usuario:
    """Retorna el usuario autenticado validando su tipo para mypy."""
    usuario = request.user
    assert isinstance(usuario, Usuario)
    return usuario


def iniciar_sesion(request: HttpRequest) -> HttpResponse:
    """Autentica a un usuario verificando limites, rol y credenciales."""
    if request.method == 'POST':
        ip_cliente = obtener_ip_cliente(request)
        tipo_usuario_crudo = request.POST.get('tipo_usuario') or ''
        username = (request.POST.get('username') or '').strip()
        contrasena = request.POST.get('password') or ''

        if not username or not contrasena:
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
            mensaje_bloqueo = (
                'Has superado el límite de intentos. '
                'Tu cuenta está bloqueada temporalmente por 15 minutos.'
            )
            if es_peticion_ajax(request):
                return JsonResponse({
                    'success': False,
                    'message': mensaje_bloqueo,
                }, status=429)
            return JsonResponse({
                'success': False,
                'message': mensaje_bloqueo,
            }, status=429)

        usuario = Usuario.objects.filter(username=username).first()
        if usuario is not None:
            usuario_existe = True
            contrasena_correcta = usuario.check_password(contrasena)
        else:
            usuario_existe = False
            check_password(contrasena, HASH_FICTICIO)
            contrasena_correcta = False

        if not contrasena_correcta:
            registrar_intento_limite('login', ip_cliente, username)
            registrador.warning(
                'Intento de inicio de sesion fallido (usuario_existe=%s)',
                usuario_existe,
            )
            return JsonResponse({
                'success': False,
                'message': 'Usuario o contraseña incorrectos.',
            }, status=401)

        if usuario is None or not usuario.is_active:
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
        request.session['rol_activo'] = tipo_usuario_normalizado
        return JsonResponse({
            'success': True,
            'tipo_usuario': tipo_usuario_respuesta,
        })
    else:
        return _renderizar_vista_inicio_sesion(request)


def registrar_usuario(request: HttpRequest) -> HttpResponse:
    """Registra un nuevo usuario institucional validando datos (D4)."""
    if request.method == 'POST':
        username = request.POST.get('username')
        nombre_completo = request.POST.get('nombre_completo')
        email = (request.POST.get('email') or '').strip().lower()
        carrera = request.POST.get('carrera')
        sede = request.POST.get('sede')
        contrasena = request.POST.get('password')
        confirmar_contrasena = request.POST.get('password2')

        es_ajax = es_peticion_ajax(request)

        if not username:
            mensaje_error = 'El nombre de usuario es requerido'
        elif not email.endswith('@inacapmail.cl'):
            mensaje_error = (
                'El correo electrónico debe terminar en @inacapmail.cl'
            )
        elif Usuario.objects.filter(email=email).exists():
            mensaje_error = 'El correo electrónico ya está registrado'
        elif contrasena != confirmar_contrasena:
            mensaje_error = 'Las contraseñas no coinciden'
        elif Usuario.objects.filter(username=username).exists():
            mensaje_error = 'El nombre de usuario ya está registrado'
        else:
            try:
                validar_nombre_completo(nombre_completo or '')
                mensaje_error = None
            except ValidationError as exc:
                mensaje_error = str(
                    exc.message if hasattr(exc, 'message') else exc
                )

        if mensaje_error:
            if es_ajax:
                return JsonResponse({
                    'success': False,
                    'message': mensaje_error,
                })
            return render(
                request,
                'cuentas/inicio_sesion.html',
                {
                    'csrf_token': get_token(request),
                    'sedes': SEDES_INSTITUCIONALES,
                    'carreras': CARRERAS_INSTITUCIONALES,
                    'error': mensaje_error,
                },
            )

        assert username is not None
        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    username=username,
                    nombre_completo=nombre_completo,
                    email=email,
                    password=contrasena,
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
                'cuentas/inicio_sesion.html',
                {
                    'csrf_token': get_token(request),
                    'sedes': SEDES_INSTITUCIONALES,
                    'carreras': CARRERAS_INSTITUCIONALES,
                    'error': mensaje_error,
                },
            )

        if es_ajax:
            return JsonResponse({
                'success': True,
                'message': (
                    'Registro exitoso. Revisa tu correo institucional '
                    'para activar la cuenta.'
                ),
            })
        return redirect('iniciar_sesion')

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
            'cuentas/confirmar_activacion.html',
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
        return redirect('iniciar_sesion')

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


def pagina_no_encontrada(
    request: HttpRequest,
    exception: Any = None,
    ruta_inexistente: Any = None,
) -> HttpResponse:
    return render(request, '404.html', status=404)


def restablecer_contrasena(request: HttpRequest, token: str) -> HttpResponse:
    token_usuario = obtener_token_valido(token, TokenUsuario.TIPO_RECUPERACION)
    if token_usuario is None:
        return JsonResponse({
            'success': False,
            'message': 'El enlace de recuperación no es válido o ya expiró.',
        }, status=400)

    if request.method == 'GET':
        return render(
            request,
            'cuentas/recuperacion_contrasena.html',
            {'token': token},
        )

    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    nueva_contrasena = request.POST.get('password_nueva') or ''
    confirmar_contrasena = request.POST.get('confirmar_password') or ''
    if nueva_contrasena != confirmar_contrasena:
        return JsonResponse(
            {'success': False, 'message': 'Las contraseñas no coinciden'}
        )

    try:
        validate_password(nueva_contrasena, token_usuario.usuario)
    except ValidationError as error:
        return JsonResponse(
            {'success': False, 'message': ' '.join(error.messages)}
        )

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
def cerrar_sesion(request: HttpRequest) -> HttpResponse:
    if request.method == 'POST':
        logout(request)
        return redirect('iniciar_sesion')
    return redirect('iniciar_sesion')


@login_required
def eliminar_cuenta(request: HttpRequest) -> HttpResponse:
    """Anonimiza y desactiva la cuenta si no posee viajes activos (D6)."""
    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    usuario = _obtener_usuario_autenticado(request)
    contrasena = request.POST.get('password')

    if not contrasena:
        return JsonResponse({
            'success': False,
            'message': 'Debes ingresar tu contraseña para eliminar la cuenta.',
        }, status=400)

    if not check_password(contrasena, usuario.password):
        return JsonResponse({
            'success': False,
            'message': 'Contraseña incorrecta',
        })

    # Rechazar si tiene viajes como conductor activos o programados (D6/C7)
    if Viaje.objects.filter(
        conductor=usuario,
        estado__in=[
            Viaje.ESTADO_PROGRAMADO,
            Viaje.ESTADO_INICIADO,
            Viaje.ESTADO_EN_VIAJE,
        ],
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
        pasajero=usuario,
        estado__in=ReservaViaje.ESTADOS_ACTIVOS,
    ).exists():
        return JsonResponse({
            'success': False,
            'message': (
                'No puedes eliminar tu cuenta porque tienes reservas '
                'activas como pasajero.'
            ),
        })

    with transaction.atomic():
        usuario.is_active = False
        usuario.first_name = ''
        usuario.last_name = ''
        usuario.nombre_completo = ''
        usuario.carrera = ''
        usuario.telefono = ''
        usuario.vehiculo = ''
        usuario.patente = ''
        usuario.es_conductor = False
        usuario.username = f'eliminado_{usuario.id}'
        usuario.email = f'eliminado_{usuario.id}@eliminado.invalid'
        usuario.set_unusable_password()
        # Se conserva estrictamente el campo sede (D6)
        usuario.save()

        # Marcar como usados sus TokenUsuario pendientes
        TokenUsuario.objects.filter(
            usuario=usuario,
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
    """Responde error 400 en edicion de perfil (JSON para AJAX o HTML) (D8)."""
    if es_peticion_ajax(request):
        return JsonResponse(
            {'success': False, 'message': mensaje_error},
            status=400,
        )
    usuario = _obtener_usuario_autenticado(request)
    usuario_recargado = Usuario.objects.get(pk=usuario.pk)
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
        return render(
            request,
            plantilla,
            {'usuario': request.user, 'error': None},
        )

    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    usuario = _obtener_usuario_autenticado(request)
    username_original = usuario.username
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
            setattr(usuario, campo, valor)

    if nuevo_username and nuevo_username != username_original:
        if (
            Usuario.objects.filter(username__iexact=nuevo_username)
            .exclude(id=usuario.id)
            .exists()
        ):
            return _responder_error_perfil(
                request,
                plantilla,
                'El nombre de usuario ya está registrado',
            )

    try:
        usuario.save()
    except IntegrityError:
        return _responder_error_perfil(
            request,
            plantilla,
            'El nombre de usuario ya está registrado',
        )

    if es_peticion_ajax(request):
        return JsonResponse({
            'success': True,
            'message': 'Perfil actualizado exitosamente',
        })

    return redirect(ruta_redireccion)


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
        'perfil_conductor',
        'cuentas/perfil_conductor.html',
    )


@login_required
def editar_usuario_pasajero(request: HttpRequest) -> HttpResponse:
    """Actualiza los campos permitidos del perfil de pasajero (D8)."""
    campos = ('username', 'carrera', 'sede', 'telefono')
    return _editar_perfil_usuario(
        request,
        campos,
        'perfil_pasajero',
        'cuentas/perfil_pasajero.html',
    )


@login_required
def cambiar_contrasena(request: HttpRequest) -> HttpResponse:
    if request.method != 'POST':
        return JsonResponse(
            {'success': False, 'message': MENSAJE_METODO_NO_PERMITIDO},
            status=405,
        )

    usuario = _obtener_usuario_autenticado(request)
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


def registro(request: HttpRequest) -> HttpResponse:
    return _renderizar_vista_inicio_sesion(request)


def vista_inicio_sesion(request: HttpRequest) -> HttpResponse:
    return _renderizar_vista_inicio_sesion(request)


@login_required
def perfil_usuario_conductor(request: HttpRequest) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    request.session['rol_activo'] = 'conductor'
    return render(
        request,
        'cuentas/perfil_conductor.html',
        {'usuario': usuario, 'error': None},
    )


@login_required
def perfil_usuario_pasajero(request: HttpRequest) -> HttpResponse:
    usuario = _obtener_usuario_autenticado(request)
    request.session['rol_activo'] = 'pasajero'
    return render(
        request,
        'cuentas/perfil_pasajero.html',
        {'usuario': usuario, 'error': None},
    )
