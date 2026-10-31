from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings

ZONA_HORARIA_DEFECTO: str = settings.TIME_ZONE


def limites_del_periodo(
    fecha_desde, fecha_hasta, zona_horaria: str = ZONA_HORARIA_DEFECTO
):
    """Convierte fechas calendario (hora de Chile) en instantes con zona.

    Devuelve (inicio, fin_exclusivo). La base de datos guarda en UTC, asi que
    comparamos contra instantes y evitamos que MySQL convierta zonas horarias:
    CONVERT_TZ devuelve NULL si el servidor no tiene cargadas sus tablas de
    zonas horarias, y eso dejaba los filtros por fecha sin resultados.
    """
    zona = ZoneInfo(zona_horaria)
    inicio = (
        datetime.combine(fecha_desde, time.min, tzinfo=zona)
        if fecha_desde else None
    )
    fin = (
        datetime.combine(
            fecha_hasta + timedelta(days=1), time.min, tzinfo=zona
        )
        if fecha_hasta else None
    )
    return inicio, fin


def filtrar_por_fecha(
    queryset,
    campo,
    fecha_desde,
    fecha_hasta,
    zona_horaria: str = ZONA_HORARIA_DEFECTO,
):
    """Filtra un queryset por un campo datetime usando dias de la zona."""
    inicio, fin = limites_del_periodo(fecha_desde, fecha_hasta, zona_horaria)
    condiciones = {}
    if inicio is not None:
        condiciones[f'{campo}__gte'] = inicio
    if fin is not None:
        condiciones[f'{campo}__lt'] = fin
    return queryset.filter(**condiciones) if condiciones else queryset
