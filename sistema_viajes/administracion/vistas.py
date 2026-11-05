from __future__ import annotations

from dataclasses import asdict
from datetime import date
import hashlib
import logging
from typing import Any, cast

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import user_passes_test
from django.core import signing
from django.core.cache import cache
from django.http import (
    HttpRequest,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseBase,
    HttpResponseForbidden,
)
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from cuentas.models import Usuario
from nucleo.http import obtener_ip_cliente
from reputacion.models import OtorgamientoRecompensa, Recompensa
from reputacion.ranking import construir_consulta_ranking, obtener_ranking

from .impacto_institucional import ServicioImpactoInstitucional
from .models import HistorialExportacion
from .report_exports import exportar_reporte, previsualizar_reporte
from .services import FiltrosPanel, ServicioPanel

registrador = logging.getLogger('usuarios.views')


def _es_administrador_modulo(usuario: Any) -> bool:
    return bool(usuario.is_authenticated and usuario.is_staff)


administrador_requerido = user_passes_test(
    _es_administrador_modulo, login_url='administracion_iniciar_sesion'
)


def limpiar_parametro(
    parametros: Any, nombre: str, por_defecto: Any = None
) -> Any:
    """Devuelve el parametro limpio o el valor por defecto si es vacio."""
    valor = parametros.get(nombre)
    return por_defecto if not valor or valor == 'None' else valor


def interpretar_fecha(parametros: Any, nombre: str) -> date | None:
    """Interpreta un parametro ISO 8601 como fecha o lanza ValueError."""
    valor = limpiar_parametro(parametros, nombre)
    if not valor:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError as error:
        raise ValueError(f'Fecha invalida: {nombre}.') from error


def _filtros_panel(parametros_consulta: Any) -> FiltrosPanel:
    def limpiar(nombre: str, por_defecto: Any = None) -> Any:
        return limpiar_parametro(parametros_consulta, nombre, por_defecto)

    def fecha(nombre: str) -> date | None:
        return interpretar_fecha(parametros_consulta, nombre)

    return FiltrosPanel(
        fecha_desde=fecha('fecha_desde'),
        fecha_hasta=fecha('fecha_hasta'),
        sede=limpiar('sede'),
        institucion=limpiar('institucion'),
        rol=limpiar('rol'),
        estado_viaje=limpiar('estado_viaje'),
        zona_horaria=limpiar('zona_horaria', settings.TIME_ZONE),
    )


def _contexto_filtros(filtros: FiltrosPanel) -> dict[str, Any]:
    valores = asdict(filtros)
    for clave in ('fecha_desde', 'fecha_hasta'):
        if valores[clave]:
            valores[clave] = valores[clave].isoformat()
    return valores


CACHE_TTL_SEDES = 24 * 60 * 60
CACHE_TTL_METRICAS_DASHBOARD = 5 * 60


def _obtener_sedes_cacheadas() -> list[str]:
    """Obtiene sedes unicas desde cache o base de datos por 24 horas (D1)."""
    return cast(
        list[str],
        cache.get_or_set(
            'catalogo_sedes_usuarios',
            lambda: list(
                Usuario.objects.values_list('sede', flat=True)
                .distinct()
                .order_by('sede')
            ),
            timeout=CACHE_TTL_SEDES,
        ),
    )


def _clave_cache_panel(filtros: FiltrosPanel) -> str:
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


@require_http_methods(['GET', 'POST'])
def administracion_iniciar_sesion(request: HttpRequest) -> HttpResponse:
    """Gestiona el inicio de sesion al panel administrativo con limites."""
    from cuentas.limites import (
        limpiar_intentos_limite,
        registrar_intento_limite,
        supera_limite,
    )

    if request.user.is_authenticated and request.user.is_staff:
        return redirect('administracion_panel')

    ip_cliente = obtener_ip_cliente(request)
    error = None

    if request.method == 'POST':
        nombre_usuario = (request.POST.get('username') or '').strip()
        contrasena = request.POST.get('password') or ''

        if supera_limite('admin_login', ip_cliente, nombre_usuario):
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

        usuario = authenticate(
            request, username=nombre_usuario, password=contrasena
        )

        if usuario is None or not usuario.is_staff:
            usuario_existe = Usuario.objects.filter(
                username=nombre_usuario
            ).exists()
            registrador.warning(
                'Intento de inicio de sesion administrativo fallido '
                '(usuario_existe=%s)',
                usuario_existe,
            )
            registrar_intento_limite(
                'admin_login', ip_cliente, nombre_usuario
            )
            error = (
                'Credenciales invalidas o cuenta sin permisos '
                'administrativos.'
            )
        else:
            limpiar_intentos_limite('admin_login', nombre_usuario)
            login(request, usuario)
            return redirect('administracion_panel')

    return render(request, 'admin_login.html', {'error': error})


@require_POST
def administracion_cerrar_sesion(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('administracion_iniciar_sesion')


@administrador_requerido
@require_GET
def administracion_panel(request: HttpRequest) -> HttpResponse:
    try:
        filtros = _filtros_panel(request.GET)
        clave_cache = _clave_cache_panel(filtros)
        dashboard = cache.get_or_set(
            clave_cache,
            lambda: ServicioPanel.obtener_metricas(filtros),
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


@administrador_requerido
@require_GET
def administracion_previsualizar_reporte(request: HttpRequest) -> HttpResponse:
    try:
        filtros = _filtros_panel(request.GET)
        previsualizacion = previsualizar_reporte(filtros, request.user)
    except (NotImplementedError, ValueError) as error:
        return render(request, 'report_preview.html', {
            'error': str(error),
            'filtros': request.GET,
            'sedes': [],
            'instituciones': [],
        }, status=400)

    return render(request, 'report_preview.html', {
        'preview': previsualizacion,
        'filtros': _contexto_filtros(filtros),
        'sedes': _obtener_sedes_cacheadas(),
        'instituciones': [],
        'export_url': reverse('administracion_exportar_reporte'),
    })


@administrador_requerido
@require_GET
def administracion_exportar_reporte(request: HttpRequest) -> HttpResponseBase:
    try:
        filtros = _filtros_panel(request.GET)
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


@administrador_requerido
@require_GET
def administracion_historial_exportaciones(
    request: HttpRequest,
) -> HttpResponse:
    exportaciones = (
        HistorialExportacion.objects.select_related('administrador').all()
    )
    return render(request, 'export_history.html', {
        'exportaciones': exportaciones,
    })


@administrador_requerido
@require_GET
def administracion_ranking(request: HttpRequest) -> HttpResponse:
    try:
        ranking = obtener_ranking(sede=request.GET.get('sede') or None)
    except ValueError as error:
        return HttpResponseBadRequest(str(error))

    return render(request, 'ranking_colaboradores.html', {
        'ranking': ranking,
        'recompensas': Recompensa.objects.filter(activa=True),
        'min_evaluaciones': 3,
        'assign_reward_url': reverse('administracion_asignar_recompensa'),
    })


@administrador_requerido
@require_POST
def administracion_asignar_recompensa(request: HttpRequest) -> HttpResponse:
    if (
        not request.user.is_superuser
        and not request.user.has_perm('usuarios.otorgar_recompensas')
    ):
        return HttpResponseForbidden(
            'No tienes permiso para otorgar recompensas.'
        )

    try:
        usuario_id = signing.loads(
            request.POST.get('usuario_token', ''),
            salt='inruta-ranking-user',
        )
        recompensa_id = request.POST.get('recompensa_id')
        if not recompensa_id:
            raise ValueError('Recompensa requerida')
        recompensa = Recompensa.objects.get(
            pk=int(recompensa_id),
            activa=True,
        )
    except (
        signing.BadSignature,
        Recompensa.DoesNotExist,
        ValueError,
        TypeError,
    ):
        return HttpResponseBadRequest(
            'La recompensa o el usuario no son validos.'
        )

    candidato = construir_consulta_ranking(
        min_viajes=recompensa.viajes_completados_minimos,
        min_evaluaciones=recompensa.evaluaciones_minimas,
    ).filter(
        evaluado_id=usuario_id,
        reputacion__gte=recompensa.reputacion_minima,
    ).first()
    if candidato is None:
        return HttpResponseForbidden(
            'El usuario ya no cumple los criterios de elegibilidad.'
        )

    OtorgamientoRecompensa.objects.get_or_create(
        recompensa=recompensa,
        usuario_id=usuario_id,
        defaults={
            'puntuacion_ranking': candidato['reputacion'],
            'viajes_completados': candidato['viajes_completados'],
            'evaluaciones_validas': candidato['evaluaciones_validas'],
        },
    )
    return redirect('administracion_ranking')
