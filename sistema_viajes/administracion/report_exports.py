from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import date
from decimal import Decimal
import io
from typing import Any

from django.http import (
    FileResponse,
    HttpResponseBase,
    StreamingHttpResponse,
)
from django.utils import timezone

from nucleo.referencias import crear_referencia_usuario
from trazabilidad.models import RegistroEventoViaje

from .filtros_eventos import aplicar_filtros_eventos
from .models import HistorialExportacion
from .services import FiltrosPanel, ServicioPanel

EVENTOS_CANCELACION = [
    RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
    RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
]


def previsualizar_reporte(
    filtros: FiltrosPanel,
    administrador: Any,
) -> dict[str, Any]:
    """Devuelve el resumen y cantidad de filas antes de exportar."""
    metricas = ServicioPanel.obtener_metricas(filtros)
    filas = construir_consulta_reporte(filtros)
    filtros_serializados = serializar_filtros(filtros)
    resumen = _convertir_json_seguro(metricas['resumen'])

    return {
        'periodo': {
            'desde': (
                filtros.fecha_desde.isoformat()
                if filtros.fecha_desde
                else None
            ),
            'hasta': (
                filtros.fecha_hasta.isoformat()
                if filtros.fecha_hasta
                else None
            ),
        },
        'filtros_aplicados': filtros_serializados,
        'cantidad_registros': filas.count(),
        'resumen': resumen,
        'administrador_id': administrador.pk,
        'formatos_disponibles': [
            HistorialExportacion.FORMATO_CSV,
            HistorialExportacion.FORMATO_PDF,
        ],
    }


def construir_consulta_reporte(filtros: FiltrosPanel) -> Any:
    """Construye el queryset filtrado de eventos exportables."""
    eventos = aplicar_filtros_eventos(
        RegistroEventoViaje.objects.select_related(
            'viaje',
            'viaje__conductor',
            'usuario_actor',
            'usuario_afectado',
        ),
        filtros,
    )
    if filtros.institucion is not None:
        raise NotImplementedError(
            'El filtro por institucion requiere un campo institucion '
            'en Usuario.'
        )

    return eventos.order_by('-ocurrido_en', '-pk')


class BufferEco:
    """Pseudo-buffer que retorna el valor escrito para streaming (D4)."""

    def write(self, valor: Any) -> Any:
        return valor


def exportar_reporte_csv(
    filtros: FiltrosPanel,
    administrador: Any,
    proposito: str,
) -> StreamingHttpResponse:
    """Genera un CSV anonimizado por streaming y registra la exportacion."""
    filas = construir_consulta_reporte(filtros)
    filtros_serializados = serializar_filtros(filtros)
    buffer_eco = BufferEco()
    escritor = csv.writer(buffer_eco)

    def generador_csv():
        yield '\ufeff'
        cabeceras = [
            'fecha',
            'evento',
            'sede',
            'ruta',
            'usuario_actor_ref',
            'usuario_afectado_ref',
        ]
        yield escritor.writerow(cabeceras)

        cantidad = 0
        for fila in filas.iterator(chunk_size=1000):
            yield escritor.writerow(_crear_fila_csv(fila))
            cantidad += 1

        _registrar_exportacion(
            administrador=administrador,
            filtros=filtros_serializados,
            proposito=proposito,
            formato=HistorialExportacion.FORMATO_CSV,
            cantidad=cantidad,
            nombre_archivo='reporte_institucional.csv',
        )

    respuesta = StreamingHttpResponse(
        generador_csv(),
        content_type='text/csv; charset=utf-8',
    )
    respuesta['Content-Disposition'] = (
        'attachment; filename="reporte_institucional.csv"'
    )
    return respuesta


def exportar_reporte(
    filtros: FiltrosPanel,
    administrador: Any,
    proposito: str,
    formato: str,
) -> HttpResponseBase:
    """Selecciona el generador de archivo segun el formato solicitado."""
    if formato == HistorialExportacion.FORMATO_CSV:
        return exportar_reporte_csv(filtros, administrador, proposito)
    if formato == HistorialExportacion.FORMATO_PDF:
        return exportar_reporte_pdf(filtros, administrador, proposito)
    raise ValueError('El formato debe ser csv o pdf.')


def exportar_reporte_pdf(
    filtros: FiltrosPanel,
    administrador: Any,
    proposito: str,
) -> FileResponse:
    """Genera un PDF anonimizado en streaming mediante FileResponse (D2)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Table,
            TableStyle,
        )
    except ImportError as error:
        raise RuntimeError(
            'La exportacion PDF requiere instalar reportlab.'
        ) from error

    filas = construir_consulta_reporte(filtros)
    filtros_serializados = serializar_filtros(filtros)
    bufer = io.BytesIO()
    documento = SimpleDocTemplate(
        bufer,
        pagesize=landscape(A4),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    estilos = getSampleStyleSheet()
    datos = [
        [
            'Fecha',
            'Evento',
            'Sede',
            'Ruta',
            'Usuario actor',
            'Usuario afectado',
        ],
    ]
    cantidad = 0
    for fila in filas.iterator(chunk_size=1000):
        datos.append(_crear_fila_csv(fila))
        cantidad += 1

    tabla = Table(datos, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4e79')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ]))
    documento.build([
        Paragraph('Reporte institucional de trazabilidad', estilos['Title']),
        tabla,
    ])

    nombre_archivo = 'reporte_institucional.pdf'
    _registrar_exportacion(
        administrador=administrador,
        filtros=filtros_serializados,
        proposito=proposito,
        formato=HistorialExportacion.FORMATO_PDF,
        cantidad=cantidad,
        nombre_archivo=nombre_archivo,
    )
    bufer.seek(0)
    return FileResponse(
        bufer,
        as_attachment=True,
        filename=nombre_archivo,
        content_type='application/pdf',
    )


def serializar_filtros(filtros: FiltrosPanel) -> dict[str, Any]:
    """Convierte los filtros del dataclass a un diccionario serializable."""
    valores = asdict(filtros)
    for clave, valor in valores.items():
        if isinstance(valor, date):
            valores[clave] = valor.isoformat()
    return valores


def _crear_fila_csv(fila: Any) -> list[str]:
    return [
        _formatear_fecha_hora(fila.ocurrido_en),
        fila.get_tipo_evento_display(),
        fila.viaje.conductor.sede if fila.viaje else '',
        _crear_ruta(fila),
        crear_referencia_usuario(fila.usuario_actor_id),
        crear_referencia_usuario(fila.usuario_afectado_id),
    ]


def _crear_ruta(fila: Any) -> str:
    if not fila.viaje:
        return ''
    return f'{fila.viaje.origen} -> {fila.viaje.destino}'


MESES_CORTOS_ES: dict[int, str] = {
    1: 'ene',
    2: 'feb',
    3: 'mar',
    4: 'abr',
    5: 'may',
    6: 'jun',
    7: 'jul',
    8: 'ago',
    9: 'sept',
    10: 'oct',
    11: 'nov',
    12: 'dic',
}


def _formatear_fecha_hora(valor: Any) -> str:
    dt_local = timezone.localtime(valor)
    mes = MESES_CORTOS_ES.get(dt_local.month, '')
    return (
        f'{dt_local.day:02d} {mes} {dt_local.year}, '
        f'{dt_local:%H:%M}'
    )


def _registrar_exportacion(
    administrador: Any,
    filtros: dict[str, Any],
    proposito: str,
    formato: str,
    cantidad: int,
    nombre_archivo: str,
) -> HistorialExportacion:
    return HistorialExportacion.objects.create(
        administrador=administrador,
        periodo_desde=_fecha_desde_filtro(filtros.get('fecha_desde')),
        periodo_hasta=_fecha_desde_filtro(filtros.get('fecha_hasta')),
        filtros=filtros,
        formato=formato,
        proposito=proposito,
        cantidad_registros=cantidad,
        nombre_archivo=nombre_archivo,
        estado=HistorialExportacion.ESTADO_COMPLETADA,
    )


def _fecha_desde_filtro(valor: str | None) -> date | None:
    return date.fromisoformat(valor) if valor else None


def _convertir_json_seguro(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {
            clave: _convertir_json_seguro(elemento)
            for clave, elemento in valor.items()
        }
    if isinstance(valor, list):
        return [_convertir_json_seguro(elemento) for elemento in valor]
    if isinstance(valor, (date, Decimal)):
        return str(valor)
    return valor
