"""Constantes institucionales y literales compartidos de InRuta."""
from __future__ import annotations

from django.http import HttpRequest

CARRERAS_INSTITUCIONALES: list[str] = [
    'Analista Programador',
    'Ingeniería en Informática',
    'Ingeniería en Ciberseguridad',
    'Ingeniería en Automatización',
    'Ingeniería en Administración',
]

SEDES_INSTITUCIONALES: list[str] = [
    'San Pedro de la Paz',
    'Concepción-Talcahuano',
    'Chillán',
    'Los Ángeles',
    'Temuco',
]

ESTACIONAMIENTO_POR_DEFECTO: str = 'Estacionamiento Principal'

ESTACIONAMIENTOS_POR_SEDE: dict[str, list[str]] = {
    'San Pedro de la Paz': [
        'Estacionamiento Torre A',
        'Estacionamiento Torre B',
    ],
    'Concepción-Talcahuano': [ESTACIONAMIENTO_POR_DEFECTO],
    'Chillán': [ESTACIONAMIENTO_POR_DEFECTO],
    'Los Ángeles': [ESTACIONAMIENTO_POR_DEFECTO],
    'Temuco': [ESTACIONAMIENTO_POR_DEFECTO],
}

# Prioridades de alerta repetidas 3 o mas veces en vistas y servicios
PRIORIDAD_ALERTA_MEDIA: str = 'media'
PRIORIDAD_ALERTA_ALTA: str = 'alta'

# Cabecera y valor estandar para deteccion de peticiones AJAX
CABECERA_SOLICITUD_AJAX: str = 'X-Requested-With'
VALOR_SOLICITUD_AJAX: str = 'XMLHttpRequest'

# Mensajes de validacion y HTTP repetidos 3 o mas veces
MENSAJE_VIAJE_NO_EXISTE: str = 'El viaje solicitado no existe.'
MENSAJE_METODO_NO_PERMITIDO_PUNTO: str = 'Método no permitido.'
MENSAJE_METODO_NO_PERMITIDO: str = 'Método no permitido'


def es_peticion_ajax(request: HttpRequest) -> bool:
    """Determina si la peticion HTTP proviene de una llamada AJAX."""
    return (
        request.headers.get(CABECERA_SOLICITUD_AJAX) == VALOR_SOLICITUD_AJAX
    )

