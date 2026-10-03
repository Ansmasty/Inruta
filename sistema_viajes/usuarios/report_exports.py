import csv
import hashlib
import hmac
import io
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone

from .models import HistorialExportacion, RegistroEventoViaje
from .services import FiltrosDashboard, ServicioDashboard


EVENTOS_CANCELACION = [
    RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
    RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
]


def previsualizar_reporte(
    filters: FiltrosDashboard,
    administrator: Any,
) -> dict[str, Any]:
    """Devuelve el resumen y cantidad de filas antes de exportar."""
    metrics = ServicioDashboard.obtener_metricas(filters)
    rows = construir_consulta_reporte(filters)
    serialized_filters = serializar_filtros(filters)
    resumen = _convertir_json_seguro(metrics['resumen'])

    return {
        'periodo': {
            'desde': filters.fecha_desde.isoformat() if filters.fecha_desde else None,
            'hasta': filters.fecha_hasta.isoformat() if filters.fecha_hasta else None,
        },
        'filtros_aplicados': serialized_filters,
        'cantidad_registros': rows.count(),
        'resumen': resumen,
        'administrador_id': administrator.pk,
        'formatos_disponibles': [
            HistorialExportacion.FORMATO_CSV,
            HistorialExportacion.FORMATO_PDF,
        ],
    }


def construir_consulta_reporte(filters: FiltrosDashboard) -> Any:
    """Construye el queryset filtrado de eventos exportables."""
    eventos = RegistroEventoViaje.objects.select_related(
        'viaje',
        'viaje__conductor',
        'usuario_actor',
        'usuario_afectado',
    ).annotate(
        fecha_periodo=TruncDate(
            'ocurrido_en',
            tzinfo=ZoneInfo(filters.zona_horaria),
        )
    )

    if filters.fecha_desde:
        eventos = eventos.filter(fecha_periodo__gte=filters.fecha_desde)
    if filters.fecha_hasta:
        eventos = eventos.filter(fecha_periodo__lte=filters.fecha_hasta)
    if filters.sede:
        eventos = eventos.filter(viaje__conductor__sede=filters.sede)
    if filters.estado_viaje:
        eventos = eventos.filter(
            viaje__activo=(filters.estado_viaje == 'activo')
        )
    if filters.rol == 'conductor':
        eventos = eventos.filter(viaje__conductor__isnull=False)
    elif filters.rol == 'pasajero':
        eventos = eventos.filter(usuario_afectado__isnull=False)
    if filters.institucion is not None:
        raise NotImplementedError(
            'El filtro por institucion requiere un campo institucion en Usuario.'
        )

    return eventos.order_by('ocurrido_en', 'pk')


def exportar_reporte_csv(
    filters: FiltrosDashboard,
    administrator: Any,
    purpose: str,
) -> HttpResponse:
    """Genera un CSV anonimizado y registra la exportacion completada."""
    rows = construir_consulta_reporte(filters)
    serialized_filters = serializar_filtros(filters)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="reporte_institucional.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow([
        'fecha',
        'evento',
        'sede',
        'ruta',
        'usuario_actor_ref',
        'usuario_afectado_ref',
    ])

    count = 0
    for row in rows.iterator(chunk_size=1000):
        writer.writerow(_crear_fila_csv(row))
        count += 1

    _registrar_exportacion(
        administrator=administrator,
        filters=serialized_filters,
        purpose=purpose,
        format_name=HistorialExportacion.FORMATO_CSV,
        count=count,
        filename='reporte_institucional.csv',
    )
    return response


def exportar_reporte(
    filters: FiltrosDashboard,
    administrator: Any,
    purpose: str,
    format_name: str,
) -> HttpResponse:
    """Selecciona el generador de archivo segun el formato solicitado."""
    if format_name == HistorialExportacion.FORMATO_CSV:
        return exportar_reporte_csv(filters, administrator, purpose)
    if format_name == HistorialExportacion.FORMATO_PDF:
        return exportar_reporte_pdf(filters, administrator, purpose)
    raise ValueError('El formato debe ser csv o pdf.')


def exportar_reporte_pdf(
    filters: FiltrosDashboard,
    administrator: Any,
    purpose: str,
) -> HttpResponse:
    """Genera un PDF anonimizado y registra la exportacion completada."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    except ImportError as error:
        raise RuntimeError(
            'La exportacion PDF requiere instalar reportlab.'
        ) from error

    rows = construir_consulta_reporte(filters)
    serialized_filters = serializar_filtros(filters)
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    styles = getSampleStyleSheet()
    data = [
        ['Fecha', 'Evento', 'Sede', 'Ruta', 'Usuario actor', 'Usuario afectado'],
    ]
    count = 0
    for row in rows.iterator(chunk_size=1000):
        data.append(_crear_fila_pdf(row))
        count += 1

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4e79')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ]))
    document.build([
        Paragraph('Reporte institucional de trazabilidad', styles['Title']),
        table,
    ])

    filename = 'reporte_institucional.pdf'
    _registrar_exportacion(
        administrator=administrator,
        filters=serialized_filters,
        purpose=purpose,
        format_name=HistorialExportacion.FORMATO_PDF,
        count=count,
        filename=filename,
    )
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def serializar_filtros(filters: FiltrosDashboard) -> dict[str, Any]:
    """Convierte los filtros del dataclass a un diccionario serializable."""
    values = asdict(filters)
    for key, value in values.items():
        if isinstance(value, date):
            values[key] = value.isoformat()
    return values


def _crear_fila_csv(row: Any) -> list[str]:
    return [
        _formatear_fecha_hora(row.ocurrido_en),
        row.get_tipo_evento_display(),
        row.viaje.conductor.sede if row.viaje else '',
        _crear_ruta(row),
        _crear_referencia_usuario(row.usuario_actor_id),
        _crear_referencia_usuario(row.usuario_afectado_id),
    ]


def _crear_fila_pdf(row: Any) -> list[str]:
    return _crear_fila_csv(row)


def _crear_ruta(row: Any) -> str:
    if not row.viaje:
        return ''
    return f'{row.viaje.origen} -> {row.viaje.destino}'


def _formatear_fecha_hora(value: Any) -> str:
    return timezone.localtime(value).isoformat()


def _crear_referencia_usuario(user_id: int | None) -> str:
    if user_id is None:
        return ''
    digest = hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        str(user_id).encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()[:12].upper()
    return f'USR-{digest}'


def _registrar_exportacion(
    administrator: Any,
    filters: dict[str, Any],
    purpose: str,
    format_name: str,
    count: int,
    filename: str,
) -> HistorialExportacion:
    return HistorialExportacion.objects.create(
        administrador=administrator,
        periodo_desde=_fecha_desde_filtro(filters.get('fecha_desde')),
        periodo_hasta=_fecha_desde_filtro(filters.get('fecha_hasta')),
        filtros=filters,
        formato=format_name,
        proposito=purpose,
        cantidad_registros=count,
        nombre_archivo=filename,
        estado=HistorialExportacion.ESTADO_COMPLETADA,
    )


def _fecha_desde_filtro(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _convertir_json_seguro(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _convertir_json_seguro(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_convertir_json_seguro(item) for item in value]
    if isinstance(value, (date, Decimal)):
        return str(value)
    return value
