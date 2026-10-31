"""Utilidades HTTP compartidas para deteccion AJAX e inspeccion de IP."""
from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest

from .constantes import CABECERA_SOLICITUD_AJAX, VALOR_SOLICITUD_AJAX


def es_peticion_ajax(request: HttpRequest) -> bool:
    """Determina si la peticion HTTP proviene de una llamada AJAX."""
    return (
        request.headers.get(CABECERA_SOLICITUD_AJAX) == VALOR_SOLICITUD_AJAX
    )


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
