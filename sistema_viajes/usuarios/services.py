from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Avg, Count, Q, Sum

from .fechas import filtrar_por_fecha
from .models import RegistroEventoViaje, ReservaViaje, Usuario, Viaje

ESTADOS_RESERVA_CONFIRMADOS: tuple[str, ...] = (
    ReservaViaje.Estado.RESERVADO,
    ReservaViaje.Estado.A_BORDO,
    ReservaViaje.Estado.DESCENDIDO,
    ReservaViaje.Estado.CONFIRMADO,
)


@dataclass(frozen=True)
class FiltrosDashboard:
    """Criterios permitidos para consultar el dashboard administrativo."""

    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    sede: str | None = None
    institucion: str | None = None
    rol: str | None = None
    estado_viaje: str | None = None
    zona_horaria: str = settings.TIME_ZONE


class ServicioDashboard:
    """Construye metricas administrativas con agregaciones de Django."""

    ROLES = {'conductor', 'pasajero'}
    ESTADOS_VIAJE = {'activo', 'inactivo'}

    @classmethod
    def obtener_metricas(
        cls, filtros: FiltrosDashboard | None = None
    ) -> dict[str, Any]:
        """Devuelve resumen y serie temporal para los filtros recibidos."""
        filtros = filtros or FiltrosDashboard()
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
    def _validar_filtros(cls, filtros: FiltrosDashboard) -> None:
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
    def _eventos_filtrados(cls, filtros: FiltrosDashboard) -> Any:
        eventos = filtrar_por_fecha(
            RegistroEventoViaje.objects.all(),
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

    @classmethod
    def _viajes_filtrados(cls, filtros: FiltrosDashboard) -> Any:
        viajes = Viaje.objects.all()

        if filtros.sede:
            viajes = viajes.filter(conductor__sede=filtros.sede)
        if filtros.estado_viaje:
            viajes = viajes.filter(activo=(filtros.estado_viaje == 'activo'))
        if filtros.rol == 'conductor':
            viajes = viajes.filter(conductor__isnull=False)
        elif filtros.rol == 'pasajero':
            viajes = viajes.filter(
                reservas_detalle__estado__in=ESTADOS_RESERVA_CONFIRMADOS
            ).distinct()
        if filtros.fecha_desde or filtros.fecha_hasta:
            viajes = viajes.filter(
                id__in=cls._eventos_filtrados(filtros).values('viaje_id')
            )

        return viajes

    @staticmethod
    def _resumen(eventos: Any, viajes_ids: Any) -> dict[str, Any]:
        return eventos.aggregate(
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
                    reservas_detalle__estado__in=ESTADOS_RESERVA_CONFIRMADOS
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
            promedio_minutos=Avg('detalles__minutos_retraso'),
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
        """Agrupa los eventos por dia calendario de la zona horaria indicada.

        El agrupado se hace en Python para no depender de las tablas de zonas
        horarias del servidor MySQL.
        """
        zona = ZoneInfo(zona_horaria)
        cancelaciones = {
            RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
        }
        dias: dict[date, dict[str, Any]] = {}
        filas = eventos.order_by('ocurrido_en', 'pk').values_list(
            'ocurrido_en', 'tipo_evento', 'viaje_id',
        )
        for ocurrido_en, tipo_evento, viaje_id in filas:
            dia = ocurrido_en.astimezone(zona).date()
            fila = dias.setdefault(dia, {
                'fecha_periodo': dia,
                'publicados': set(),
                'reservas': 0,
                'cancelaciones': 0,
                'finalizados': set(),
            })
            if (
                tipo_evento == RegistroEventoViaje.EVENTO_CREACION
                and viaje_id is not None
            ):
                fila['publicados'].add(viaje_id)
            elif tipo_evento == RegistroEventoViaje.EVENTO_RESERVA:
                fila['reservas'] += 1
            elif tipo_evento in cancelaciones:
                fila['cancelaciones'] += 1
            elif (
                tipo_evento == RegistroEventoViaje.EVENTO_TERMINO
                and viaje_id is not None
            ):
                fila['finalizados'].add(viaje_id)

        return [
            {
                'fecha_periodo': fila['fecha_periodo'],
                'viajes_publicados': len(fila['publicados']),
                'reservas': fila['reservas'],
                'cancelaciones': fila['cancelaciones'],
                'finalizaciones': len(fila['finalizados']),
            }
            for _, fila in sorted(dias.items())
        ]
