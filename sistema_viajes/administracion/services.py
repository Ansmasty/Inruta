from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, cast
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Avg, Count, FloatField, Q, Sum
from django.db.models.functions import Cast, TruncDate

from cuentas.models import Usuario
from trazabilidad.models import RegistroEventoViaje
from viajes.models import ReservaViaje, Viaje

from datetime import date, datetime, timedelta, timezone as dt_timezone

from .filtros_eventos import aplicar_filtros_eventos

ESTADOS_RESERVA_CONFIRMADOS: tuple[str, ...] = (
    ReservaViaje.ESTADOS_CONFIRMADOS
)


@dataclass(frozen=True)
class FiltrosPanel:
    """Criterios permitidos para consultar el panel administrativo."""

    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    sede: str | None = None
    institucion: str | None = None
    rol: str | None = None
    estado_viaje: str | None = None
    zona_horaria: str = settings.TIME_ZONE


class ServicioPanel:
    """Construye metricas administrativas con agregaciones de Django."""

    ROLES = {'conductor', 'pasajero'}
    ESTADOS_VIAJE = {'activo', 'inactivo'}

    @classmethod
    def obtener_metricas(
        cls, filtros: FiltrosPanel | None = None
    ) -> dict[str, Any]:
        """Devuelve resumen y serie temporal para los filtros recibidos."""
        filtros = filtros or FiltrosPanel()
        cls._validar_filtros(filtros)

        eventos = cls._eventos_filtrados(filtros)
        viajes = cls._viajes_filtrados(filtros)
        viajes_ids = viajes.values('id')

        resumen = cls._resumen(eventos, viajes_ids)
        resumen['usuarios_activos'] = cls._usuarios_activos(eventos)
        resumen['ocupacion'] = cls._ocupacion(viajes_ids)
        resumen['calidad'] = cls._calidad(eventos, resumen)

        return {
            'filtros': filtros,
            'resumen': resumen,
            'serie_temporal': cls._serie_temporal(
                eventos, filtros.zona_horaria
            ),
        }

    @classmethod
    def _validar_filtros(cls, filtros: FiltrosPanel) -> None:
        if filtros.rol is not None and filtros.rol not in cls.ROLES:
            raise ValueError('El rol debe ser conductor o pasajero.')
        if (
            filtros.estado_viaje is not None
            and filtros.estado_viaje not in cls.ESTADOS_VIAJE
        ):
            raise ValueError(
                'El estado del viaje debe ser activo o inactivo.'
            )
        if (
            filtros.fecha_desde
            and filtros.fecha_hasta
            and filtros.fecha_desde > filtros.fecha_hasta
        ):
            raise ValueError(
                'fecha_desde no puede ser posterior a fecha_hasta.'
            )
        if filtros.institucion is not None:
            raise NotImplementedError(
                'El filtro por institucion requiere un campo institucion '
                'en Usuario.'
            )
        try:
            ZoneInfo(filtros.zona_horaria)
        except Exception as error:
            raise ValueError('La zona horaria no es valida.') from error

    @classmethod
    def _eventos_filtrados(cls, filtros: FiltrosPanel) -> Any:
        return aplicar_filtros_eventos(
            RegistroEventoViaje.objects.all(), filtros
        )

    @classmethod
    def _viajes_filtrados(cls, filtros: FiltrosPanel) -> Any:
        viajes = Viaje.objects.all()

        if filtros.sede:
            viajes = viajes.filter(conductor__sede=filtros.sede)
        if filtros.estado_viaje:
            viajes = viajes.filter(activo=(filtros.estado_viaje == 'activo'))
        if filtros.rol == 'conductor':
            viajes = viajes.filter(conductor__isnull=False)
        elif filtros.rol == 'pasajero':
            viajes = viajes.filter(
                reservas_detalle__estado__in=ReservaViaje.ESTADOS_CONFIRMADOS
            ).distinct()
        if filtros.fecha_desde or filtros.fecha_hasta:
            viajes = viajes.filter(
                id__in=cls._eventos_filtrados(filtros).values('viaje_id')
            )

        return viajes

    @staticmethod
    def _resumen(eventos: Any, viajes_ids: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            eventos.aggregate(
                viajes_publicados=Count(
                    'viaje',
                    filter=Q(tipo_evento=RegistroEventoViaje.EVENTO_CREACION),
                    distinct=True,
                ),
                reservas=Count(
                    'id',
                    filter=Q(tipo_evento=RegistroEventoViaje.EVENTO_RESERVA),
                ),
                cancelaciones=Count(
                    'id',
                    filter=Q(
                        tipo_evento__in=[
                            RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
                            RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
                        ]
                    ),
                ),
                finalizaciones=Count(
                    'viaje',
                    filter=Q(tipo_evento=RegistroEventoViaje.EVENTO_TERMINO),
                    distinct=True,
                ),
            ),
        )

    @staticmethod
    def _usuarios_activos(eventos: Any) -> int:
        return Usuario.objects.filter(
            Q(eventos_realizados__in=eventos)
            | Q(eventos_afectado__in=eventos)
        ).distinct().count()

    @staticmethod
    def _ocupacion(viajes_ids: Any) -> dict[str, Any]:
        ocupados = Viaje.objects.filter(id__in=viajes_ids).aggregate(
            pasajeros=Count(
                'reservas_detalle__pasajero',
                filter=Q(
                    reservas_detalle__estado__in=(
                        ReservaViaje.ESTADOS_CONFIRMADOS
                    )
                ),
                distinct=True,
            ),
        )['pasajeros'] or 0
        cupos_disponibles = Viaje.objects.filter(id__in=viajes_ids).aggregate(
            cupos=Sum('cupos'),
        )['cupos'] or 0
        capacidad_inferida = ocupados + cupos_disponibles
        porcentaje = (
            (Decimal(ocupados) / Decimal(capacidad_inferida) * 100)
            if capacidad_inferida
            else Decimal('0')
        )
        return {
            'pasajeros': ocupados,
            'cupos_disponibles': cupos_disponibles,
            'capacidad_inferida': capacidad_inferida,
            'porcentaje': porcentaje,
        }

    @staticmethod
    def _calidad(eventos: Any, resumen: dict[str, Any]) -> dict[str, Any]:
        retrasos = eventos.filter(
            tipo_evento=RegistroEventoViaje.EVENTO_RETRASO,
        ).aggregate(
            promedio_minutos=Avg(
                Cast('detalles__minutos_retraso', output_field=FloatField())
            ),
        )['promedio_minutos']
        publicados = resumen['viajes_publicados']
        return {
            'tasa_finalizacion': (
                Decimal(resumen['finalizaciones']) / Decimal(publicados) * 100
                if publicados else Decimal('0')
            ),
            'tasa_cancelacion': (
                Decimal(resumen['cancelaciones']) / Decimal(publicados) * 100
                if publicados else Decimal('0')
            ),
            'promedio_retraso_minutos': retrasos or Decimal('0'),
        }

    @staticmethod
    def _serie_temporal(
        eventos: Any, zona_horaria: str
    ) -> list[dict[str, Any]]:
        """Agrupa los eventos por dia calendario en la base de datos."""
        zona = ZoneInfo(zona_horaria)

        def _consultar(tz_actual: Any) -> list[dict[str, Any]]:
            return list(
                eventos.annotate(
                    fecha_periodo=TruncDate('ocurrido_en', tzinfo=tz_actual)
                )
                .values('fecha_periodo')
                .annotate(
                    viajes_publicados=Count(
                        'viaje_id',
                        filter=Q(
                            tipo_evento=RegistroEventoViaje.EVENTO_CREACION
                        ),
                        distinct=True,
                    ),
                    reservas=Count(
                        'id',
                        filter=Q(
                            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA
                        ),
                    ),
                    cancelaciones=Count(
                        'id',
                        filter=Q(
                            tipo_evento__in=[
                                RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
                                RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
                            ]
                        ),
                    ),
                    finalizaciones=Count(
                        'viaje_id',
                        filter=Q(
                            tipo_evento=RegistroEventoViaje.EVENTO_TERMINO
                        ),
                        distinct=True,
                    ),
                )
                .order_by('fecha_periodo')
            )

        serie = _consultar(zona)
        if serie and all(fila.get('fecha_periodo') is None for fila in serie):
            serie = _consultar(dt_timezone.utc)
        return serie
