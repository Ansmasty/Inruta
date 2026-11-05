"""Funciones auxiliares compartidas para filtrado de eventos y viajes."""
from __future__ import annotations

from typing import Any

from nucleo.fechas import filtrar_por_fecha


def aplicar_filtros_eventos(queryset: Any, filtros: Any) -> Any:
    """Aplica filtros de fecha, sede, estado_viaje y rol sobre eventos."""
    eventos = filtrar_por_fecha(
        queryset,
        'ocurrido_en',
        filtros.fecha_desde,
        filtros.fecha_hasta,
        filtros.zona_horaria,
    )
    if filtros.sede:
        eventos = eventos.filter(viaje__conductor__sede=filtros.sede)
    if filtros.estado_viaje:
        eventos = eventos.filter(
            viaje__activo=(filtros.estado_viaje == 'activo')
        )
    if filtros.rol == 'conductor':
        eventos = eventos.filter(viaje__conductor__isnull=False)
    elif filtros.rol == 'pasajero':
        eventos = eventos.filter(usuario_afectado__isnull=False)
    return eventos


def aplicar_filtros_sede_y_fecha(
    queryset: Any,
    filtros: Any,
    campo_sede: str,
    campo_fecha: str,
) -> Any:
    """Filtra por sede y rango de fechas respetando el orden de joins."""
    resultado = queryset
    if filtros and filtros.sede:
        resultado = resultado.filter(**{campo_sede: filtros.sede})
    if filtros:
        resultado = filtrar_por_fecha(
            resultado,
            campo_fecha,
            filtros.fecha_desde,
            filtros.fecha_hasta,
            filtros.zona_horaria,
        )
    return resultado
