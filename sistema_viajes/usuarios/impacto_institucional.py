from decimal import Decimal
from typing import Any

from django.db.models import (
    Count,
    DecimalField,
    Exists,
    ExpressionWrapper,
    F,
    OuterRef,
    Q,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, ExtractHour

from .fechas import filtrar_por_fecha
from .models import RegistroEventoViaje, ReservaViaje, Viaje

ESTADOS_RESERVA_CONFIRMADOS: tuple[str, ...] = (
    ReservaViaje.Estado.RESERVADO,
    ReservaViaje.Estado.A_BORDO,
    ReservaViaje.Estado.DESCENDIDO,
    ReservaViaje.Estado.CONFIRMADO,
)


class ServicioImpactoInstitucional:
    """Calcula indicadores ESG y logisticos con agregaciones del ORM."""

    @staticmethod
    def _viajes_completados(filtros: Any = None) -> Any:
        """Construye la consulta base de viajes terminados no cancelados."""
        viajes = (
            Viaje.objects
            .filter(
                trayecto__isnull=False,
                eventos_trazabilidad__tipo_evento=(
                    RegistroEventoViaje.EVENTO_TERMINO
                ),
            )
            .exclude(
                eventos_trazabilidad__tipo_evento=(
                    RegistroEventoViaje.EVENTO_CANCELACION_VIAJE
                ),
            )
        )
        if filtros and filtros.sede:
            viajes = viajes.filter(conductor__sede=filtros.sede)
        if filtros:
            viajes = filtrar_por_fecha(
                viajes,
                'eventos_trazabilidad__ocurrido_en',
                filtros.fecha_desde,
                filtros.fecha_hasta,
                filtros.zona_horaria,
            )
        return viajes

    @staticmethod
    def _reservas_validas(filtros: Any = None) -> Any:
        """Construye reservas de viajes terminados sin duplicar filas."""
        viajes_terminados = RegistroEventoViaje.objects.filter(
            viaje_id=OuterRef('viaje_id'),
            tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
        )
        viajes_cancelados = RegistroEventoViaje.objects.filter(
            viaje_id=OuterRef('viaje_id'),
            tipo_evento=RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
        )
        reservas = RegistroEventoViaje.objects.filter(
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            viaje__trayecto__isnull=False,
        ).annotate(
            viaje_terminado=Exists(viajes_terminados),
            viaje_cancelado=Exists(viajes_cancelados),
        ).filter(
            viaje_terminado=True,
            viaje_cancelado=False,
        )
        if filtros and filtros.sede:
            reservas = reservas.filter(viaje__conductor__sede=filtros.sede)
        if filtros:
            reservas = filtrar_por_fecha(
                reservas,
                'ocurrido_en',
                filtros.fecha_desde,
                filtros.fecha_hasta,
                filtros.zona_horaria,
            )
        return reservas

    @classmethod
    def obtener_impacto_ambiental(cls, filtros: Any = None) -> dict[str, Any]:
        """Devuelve CO2 evitado, pasajeros y vehiculos fuera de circulacion."""
        reservas = cls._reservas_validas(filtros)
        co2_por_reserva = ExpressionWrapper(
            F('viaje__trayecto__distancia_km')
            * F('viaje__trayecto__factor_co2_kg_km'),
            output_field=DecimalField(max_digits=14, decimal_places=3),
        )
        return reservas.aggregate(
            co2_kg=Coalesce(Sum(co2_por_reserva), Value(Decimal('0'))),
            vehiculos_evitados=Count('usuario_afectado', distinct=True),
            pasajeros_movilizados=Count('usuario_afectado', distinct=True),
        )

    @classmethod
    def obtener_ahorro_economico(cls, filtros: Any = None) -> dict[str, Any]:
        """Calcula el ahorro estimado de combustible de los pasajeros."""
        reservas = cls._reservas_validas(filtros)
        ahorro_por_reserva = ExpressionWrapper(
            F('viaje__trayecto__distancia_km')
            * F('viaje__trayecto__costo_combustible_km'),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
        return reservas.aggregate(
            ahorro_combustible=Coalesce(
                Sum(ahorro_por_reserva),
                Value(Decimal('0')),
            ),
            viajes_con_ahorro=Count('id', distinct=True),
        )

    @staticmethod
    def obtener_top_comunas(origen: bool = True, filtros: Any = None) -> Any:
        """Agrupa viajes completados por comuna de origen o destino."""
        campo = (
            'trayecto__comuna_origen'
            if origen
            else 'trayecto__comuna_destino'
        )
        return (
            ServicioImpactoInstitucional._viajes_completados(filtros)
            .values(campo)
            .annotate(
                viajes=Count('id', distinct=True),
                pasajeros=Count(
                    'reservas_detalle__pasajero',
                    filter=Q(
                        reservas_detalle__estado__in=(
                            ESTADOS_RESERVA_CONFIRMADOS
                        )
                    ),
                    distinct=True,
                ),
            )
            .order_by('-pasajeros', '-viajes')[:10]
        )

    @staticmethod
    def obtener_rutas_mayor_demanda(filtros: Any = None) -> Any:
        """Identifica rutas con mayor cantidad de reservas validas."""
        eventos = (
            RegistroEventoViaje.objects
            .filter(
                tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
                viaje__activo=True,
                viaje__trayecto__isnull=False,
            )
            .exclude(
                viaje__eventos_trazabilidad__tipo_evento=(
                    RegistroEventoViaje.EVENTO_CANCELACION_VIAJE
                ),
            )
        )
        if filtros and filtros.sede:
            eventos = eventos.filter(viaje__conductor__sede=filtros.sede)
        if filtros:
            eventos = filtrar_por_fecha(
                eventos,
                'ocurrido_en',
                filtros.fecha_desde,
                filtros.fecha_hasta,
                filtros.zona_horaria,
            )
        return (
            eventos
            .values(
                'viaje__trayecto__comuna_origen',
                'viaje__trayecto__comuna_destino',
            )
            .annotate(
                reservas=Count('id', distinct=True),
                usuarios=Count('usuario_afectado', distinct=True),
            )
            .order_by('-reservas')[:10]
        )

    @staticmethod
    def obtener_horarios_punta(filtros: Any = None) -> Any:
        """Distribuye viajes activos por hora mediante una agregacion SQL."""
        viajes = Viaje.objects.filter(activo=True)
        if filtros and filtros.sede:
            viajes = viajes.filter(conductor__sede=filtros.sede)
        if filtros:
            viajes = filtrar_por_fecha(
                viajes,
                'creado_en',
                filtros.fecha_desde,
                filtros.fecha_hasta,
                filtros.zona_horaria,
            )
        return (
            viajes
            .annotate(hora_punta=ExtractHour('hora'))
            .values('hora_punta')
            .annotate(
                viajes=Count('id', distinct=True),
                pasajeros=Count(
                    'reservas_detalle__pasajero',
                    filter=Q(
                        reservas_detalle__estado__in=(
                            ESTADOS_RESERVA_CONFIRMADOS
                        )
                    ),
                    distinct=True,
                ),
            )
            .order_by('hora_punta')
        )

    @classmethod
    def obtener_indicadores(cls, filtros: Any = None) -> dict[str, Any]:
        """Compone el paquete institucional para el dashboard."""
        return {
            'ambiental': cls.obtener_impacto_ambiental(filtros),
            'economico': cls.obtener_ahorro_economico(filtros),
            'comunas_origen': cls.obtener_top_comunas(
                origen=True, filtros=filtros
            ),
            'comunas_destino': cls.obtener_top_comunas(
                origen=False, filtros=filtros
            ),
            'rutas_demanda': cls.obtener_rutas_mayor_demanda(filtros),
            'horarios_punta': cls.obtener_horarios_punta(filtros),
        }
