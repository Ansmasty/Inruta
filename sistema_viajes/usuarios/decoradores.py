"""Decoradores HTTP reutilizables para vistas de la aplicacion usuarios."""
from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest

from .constantes import MENSAJE_METODO_NO_PERMITIDO_PUNTO


def solo_post(
    vista: Callable[..., HttpResponse],
) -> Callable[..., HttpResponse]:
    """Rechaza peticiones distintas de POST con estado 400 y texto fijo."""
    @wraps(vista)
    def envoltura(
        request: HttpRequest, *args: Any, **kwargs: Any
    ) -> HttpResponse:
        if request.method != 'POST':
            return HttpResponseBadRequest(MENSAJE_METODO_NO_PERMITIDO_PUNTO)
        return vista(request, *args, **kwargs)

    return envoltura
