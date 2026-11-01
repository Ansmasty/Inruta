"""Funciones auxiliares para ejecutar y responder acciones de viaje."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from django.contrib import messages
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect

from nucleo.http import es_peticion_ajax

ResultadoAccionViaje = tuple[str, dict[str, Any], bool]


def responder_error_accion_viaje(
    request: HttpRequest,
    error: BaseException,
    destino_redireccion: str,
    **kwargs_redireccion: Any,
) -> HttpResponse:
    """Construye la respuesta de error controlado (400 JSON o redirect)."""
    mensaje_error = (
        error.message if hasattr(error, 'message') else str(error)
    )
    if es_peticion_ajax(request):
        return JsonResponse(
            {'success': False, 'message': mensaje_error}, status=400
        )
    messages.error(request, mensaje_error)
    return cast(
        HttpResponse, redirect(destino_redireccion, **kwargs_redireccion)
    )


def ejecutar_accion_viaje(
    request: HttpRequest,
    accion: Callable[[], ResultadoAccionViaje],
    destino_redireccion: str,
    excepciones_controladas: tuple[type[BaseException], ...],
    **kwargs_redireccion: Any,
) -> HttpResponse:
    """Ejecuta una accion del ciclo de vida y formatea su respuesta HTTP."""
    try:
        mensaje, datos_extra, es_warning = accion()
        if es_peticion_ajax(request):
            cuerpo: dict[str, Any] = {'success': True, 'message': mensaje}
            cuerpo.update(datos_extra)
            return JsonResponse(cuerpo)
        if es_warning:
            messages.warning(request, mensaje)
        else:
            messages.success(request, mensaje)
    except excepciones_controladas as error:
        return responder_error_accion_viaje(
            request, error, destino_redireccion, **kwargs_redireccion
        )
    return cast(
        HttpResponse, redirect(destino_redireccion, **kwargs_redireccion)
    )
