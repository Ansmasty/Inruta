import hashlib
import hmac
from typing import Any

from django.conf import settings
from django.core import signing
from django.db.models import Avg, Count, F, Q
from django.utils import timezone

from .models import EvaluacionUsuario, Recompensa, RegistroEventoViaje


MIN_VIAJES_POR_DEFECTO = 3
MIN_EVALUACIONES_POR_DEFECTO = 3


def construir_consulta_ranking(
    sede: str | None = None,
    min_viajes: int = MIN_VIAJES_POR_DEFECTO,
    min_evaluaciones: int = MIN_EVALUACIONES_POR_DEFECTO,
) -> Any:
    """Construye la consulta ORM de candidatos con actividad validada."""
    evaluaciones = EvaluacionUsuario.objects.filter(
        evaluador__isnull=False,
        evaluado__isnull=False,
        viaje__isnull=False,
        viaje__eventos_trazabilidad__tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
    ).exclude(
        evaluador=F('evaluado'),
    ).exclude(
        viaje__eventos_trazabilidad__tipo_evento__in=[
            RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
            RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
        ],
    ).filter(
        Q(viaje__conductor=F('evaluador'))
        | Q(viaje__pasajeros=F('evaluador')),
        Q(viaje__conductor=F('evaluado'))
        | Q(viaje__pasajeros=F('evaluado')),
    )

    if sede:
        evaluaciones = evaluaciones.filter(
            evaluado__sede=sede,
        )

    return evaluaciones.values(
        'evaluado_id',
    ).annotate(
        reputacion=Avg('puntuacion'),
        evaluaciones_validas=Count('id', distinct=True),
        viajes_completados=Count('viaje_id', distinct=True),
    ).filter(
        evaluaciones_validas__gte=min_evaluaciones,
        viajes_completados__gte=min_viajes,
    ).order_by(
        '-reputacion',
        '-viajes_completados',
        '-evaluaciones_validas',
        'evaluado_id',
    )


def obtener_ranking(
    sede: str | None = None,
    limit: int = 50,
    min_viajes: int = MIN_VIAJES_POR_DEFECTO,
    min_evaluaciones: int = MIN_EVALUACIONES_POR_DEFECTO,
) -> list[dict[str, Any]]:
    """Devuelve el ranking limitado y con identificadores anonimizados."""
    if limit < 1 or limit > 100:
        raise ValueError('El limite debe estar entre 1 y 100.')
    if min_viajes < 1 or min_evaluaciones < 1:
        raise ValueError('Los umbrales deben ser positivos.')

    ranking = construir_consulta_ranking(
        sede=sede,
        min_viajes=min_viajes,
        min_evaluaciones=min_evaluaciones,
    )[:limit]

    return [
        {
            'posicion': position,
            'usuario_ref': _crear_referencia_usuario(row['evaluado_id']),
            'usuario_token': signing.dumps(
                row['evaluado_id'],
                salt='inruta-ranking-user',
            ),
            'reputacion': row['reputacion'],
            'viajes_completados': row['viajes_completados'],
            'evaluaciones_validas': row['evaluaciones_validas'],
        }
        for position, row in enumerate(ranking, start=1)
    ]


def obtener_usuarios_elegibles_recompensa(
    recompensa: Recompensa,
    sede: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Devuelve usuarios que cumplen vigencia y umbrales de una recompensa."""
    if not recompensa.activa:
        return []
    fecha_actual = timezone.localdate()
    if recompensa.vigente_desde > fecha_actual:
        return []
    if recompensa.vigente_hasta and recompensa.vigente_hasta < fecha_actual:
        return []

    ranking = construir_consulta_ranking(
        sede=sede,
        min_viajes=recompensa.viajes_completados_minimos,
        min_evaluaciones=recompensa.evaluaciones_minimas,
    ).filter(
        reputacion__gte=recompensa.reputacion_minima,
    )[:limit]
    return list(ranking)


def _crear_referencia_usuario(user_id: int) -> str:
    """Genera una referencia estable que no revela el ID interno."""
    digest = hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        str(user_id).encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()[:12].upper()
    return f'USR-{digest}'
