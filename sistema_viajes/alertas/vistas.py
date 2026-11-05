"""Vistas para consulta y conteo de alertas del usuario."""
from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, JsonResponse

from cuentas.models import Usuario

from .models import Alerta

LIMITE_ALERTAS_PANEL: int = 25


def _obtener_usuario_autenticado(request: HttpRequest) -> Usuario:
    """Retorna el usuario autenticado validando su tipo para mypy."""
    usuario = request.user
    assert isinstance(usuario, Usuario)
    return usuario


@login_required
def ver_alertas(request: HttpRequest) -> JsonResponse:
    """Devuelve las alertas del usuario y las marca como leidas."""
    usuario = _obtener_usuario_autenticado(request)
    alertas_usuario = Alerta.objects.filter(usuario=usuario)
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
def contar_alertas_no_leidas(request: HttpRequest) -> JsonResponse:
    """Devuelve la cantidad de alertas no leidas del usuario autenticado."""
    usuario = _obtener_usuario_autenticado(request)
    alertas_no_leidas_count = Alerta.objects.filter(
        usuario=usuario, leida=False
    ).count()
    return JsonResponse({'no_leidas_count': alertas_no_leidas_count})
