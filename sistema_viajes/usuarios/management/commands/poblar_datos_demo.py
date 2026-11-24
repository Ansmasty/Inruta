"""Comando idempotente para poblar 100 usuarios demo y viajes en InRuta."""
from __future__ import annotations

from argparse import ArgumentParser
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import os
from typing import Any
from zoneinfo import ZoneInfo

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from alertas.models import Alerta
from cuentas.models import Carrera, Sede, Usuario
from nucleo.constantes import (
    CARRERAS_INSTITUCIONALES,
    ESTACIONAMIENTOS_POR_SEDE,
    ESTACIONAMIENTO_POR_DEFECTO,
    PRIORIDAD_ALERTA_ALTA,
    PRIORIDAD_ALERTA_MEDIA,
    SEDES_INSTITUCIONALES,
)
from reputacion.models import (
    EvaluacionUsuario,
    OtorgamientoRecompensa,
    Recompensa,
)
from trazabilidad.models import RegistroEventoViaje
from viajes.models import (
    HistorialCancelacionViaje,
    ReservaViaje,
    TrayectoGeografico,
    Viaje,
)

PREFIJO_DEMO: str = 'demo_'
PREFIJO_RECOMPENSA_DEMO: str = 'Beneficio Demo:'
VARIABLE_ENTORNO_CLAVE: str = 'CLAVE_DEMO_INRUTA'
LONGITUD_MINIMA_CLAVE: int = 8

SEDE_CONCEPCION: str = 'Concepción-Talcahuano'
SEDE_SAN_PEDRO: str = 'San Pedro de la Paz'
SEDE_TEMUCO: str = 'Temuco'
SEDE_CHILLAN: str = 'Chillán'
SEDE_LOS_ANGELES: str = 'Los Ángeles'

TOTAL_USUARIOS_DEMO: int = 100
TOTAL_CONDUCTORES_DEMO: int = 30
TOTAL_PASAJEROS_DEMO: int = 69

ZONA_SANTIAGO = ZoneInfo('America/Santiago')

NOMBRES_DEMO: tuple[str, ...] = (
    'Ignacio',
    'Constanza',
    'Felipe',
    'Macarena',
    'Cristóbal',
    'Isidora',
    'Vicente',
    'Daniela',
    'Maximiliano',
    'Josefa',
    'Agustín',
    'Florencia',
    'Joaquín',
    'Carolina',
    'Alonso',
    'Gabriela',
    'Lucas',
    'Amanda',
    'Bastián',
    'Trinidad',
    'Renato',
    'Emilia',
    'Pablo',
    'Sofía',
    'Nicolás',
    'Paula',
    'Esteban',
    'Natalia',
)

APELLIDOS_PATERNOS_DEMO: tuple[str, ...] = (
    'González',
    'Muñoz',
    'Rojas',
    'Díaz',
    'Pérez',
    'Soto',
    'Contreras',
    'Silva',
    'Martínez',
    'Sepúlveda',
    'Morales',
    'Rodríguez',
    'López',
    'Fuentes',
    'Hernández',
    'Torres',
    'Araya',
)

APELLIDOS_MATERNOS_DEMO: tuple[str, ...] = (
    'Flores',
    'Espinoza',
    'Valenzuela',
    'Castillo',
    'Tapia',
    'Reyes',
    'Gutiérrez',
    'Castro',
    'Pizarro',
    'Álvarez',
    'Vásquez',
    'Sánchez',
    'Fernández',
    'Ramírez',
    'Carrasco',
    'Gómez',
    'Cortés',
    'Herrera',
    'Núñez',
)

VEHICULOS_DEMO: tuple[str, ...] = (
    'Mazda 3 Gris',
    'Nissan Versa Blanco',
    'Kia Soluto Plata',
    'Chevrolet Onix Azul',
    'Hyundai Grand i10 Rojo',
    'Suzuki Baleno Negro',
    'Peugeot 208 Gris',
    'Toyota Raize Blanco',
    'MG ZS Azul',
    'Chery Tiggo 2 Plata',
)

PREFIJOS_PATENTE_DEMO: tuple[str, ...] = (
    'BCFG',
    'CDGH',
    'DFHJ',
    'FGJK',
    'GHKL',
    'HJLM',
    'JKMN',
    'KLNP',
    'LMPR',
    'MNRS',
    'NPST',
    'PRTV',
    'RSVW',
    'STWX',
    'TVXZ',
    'VWZB',
    'XZBC',
    'ZBCD',
    'BGHJ',
    'CKLM',
    'DNPR',
    'FSTV',
    'GWXZ',
    'HCDF',
    'JGHK',
)

DATOS_TRAYECTOS_DEMO: tuple[dict[str, Any], ...] = (
    {
        'origen': 'Concepción',
        'destino': 'Coronel',
        'distancia_km': Decimal('28.50'),
        'costo_combustible_km': Decimal('115.0000'),
        'factor_co2_kg_km': Decimal('0.1920'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-37.0305, -73.1408],
    },
    {
        'origen': 'Concepción',
        'destino': 'Lota',
        'distancia_km': Decimal('36.20'),
        'costo_combustible_km': Decimal('118.0000'),
        'factor_co2_kg_km': Decimal('0.1950'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-37.0944, -73.1583],
    },
    {
        'origen': 'Concepción',
        'destino': 'San Pedro de la Paz',
        'distancia_km': Decimal('11.40'),
        'costo_combustible_km': Decimal('105.0000'),
        'factor_co2_kg_km': Decimal('0.1850'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.8407, -73.1042],
    },
    {
        'origen': 'Concepción',
        'destino': 'Chiguayante',
        'distancia_km': Decimal('14.80'),
        'costo_combustible_km': Decimal('108.0000'),
        'factor_co2_kg_km': Decimal('0.1880'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.9157, -73.0239],
    },
    {
        'origen': 'Concepción',
        'destino': 'Hualpén',
        'distancia_km': Decimal('9.60'),
        'costo_combustible_km': Decimal('102.0000'),
        'factor_co2_kg_km': Decimal('0.1820'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.7937, -73.0978],
    },
    {
        'origen': 'Concepción',
        'destino': 'Talcahuano',
        'distancia_km': Decimal('14.20'),
        'costo_combustible_km': Decimal('106.0000'),
        'factor_co2_kg_km': Decimal('0.1860'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.7249, -73.1168],
    },
    {
        'origen': 'Concepción',
        'destino': 'Penco',
        'distancia_km': Decimal('16.50'),
        'costo_combustible_km': Decimal('109.0000'),
        'factor_co2_kg_km': Decimal('0.1890'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.7378, -72.9961],
    },
    {
        'origen': 'Concepción',
        'destino': 'Tomé',
        'distancia_km': Decimal('29.80'),
        'costo_combustible_km': Decimal('116.0000'),
        'factor_co2_kg_km': Decimal('0.1930'),
        'coords_origen': [-36.8270, -73.0503],
        'coords_destino': [-36.6178, -72.9567],
    },
    {
        'origen': 'Temuco',
        'destino': 'Padre Las Casas',
        'distancia_km': Decimal('8.90'),
        'costo_combustible_km': Decimal('104.0000'),
        'factor_co2_kg_km': Decimal('0.1840'),
        'coords_origen': [-38.7359, -72.5904],
        'coords_destino': [-38.7667, -72.5986],
    },
    {
        'origen': 'Chillán',
        'destino': 'San Carlos',
        'distancia_km': Decimal('25.40'),
        'costo_combustible_km': Decimal('112.0000'),
        'factor_co2_kg_km': Decimal('0.1900'),
        'coords_origen': [-36.6063, -72.1023],
        'coords_destino': [-36.4248, -71.9580],
    },
    {
        'origen': 'Los Ángeles',
        'destino': 'Mulchén',
        'distancia_km': Decimal('33.10'),
        'costo_combustible_km': Decimal('114.0000'),
        'factor_co2_kg_km': Decimal('0.1910'),
        'coords_origen': [-37.4697, -72.3537],
        'coords_destino': [-37.7189, -72.2411],
    },
)

DESTINOS_POR_SEDE: dict[str, tuple[str, ...]] = {
    SEDE_CONCEPCION: (
        'Coronel',
        'Lota',
        'San Pedro de la Paz',
        'Chiguayante',
        'Hualpén',
        'Talcahuano',
        'Penco',
        'Tomé',
    ),
    SEDE_SAN_PEDRO: (
        'Coronel',
        'Lota',
        'Chiguayante',
        'Hualpén',
        'Talcahuano',
        'Penco',
        'Tomé',
    ),
    SEDE_TEMUCO: ('Padre Las Casas',),
    SEDE_CHILLAN: ('San Carlos',),
    SEDE_LOS_ANGELES: ('Mulchén',),
}


def _obtener_clave_demo(clave_argumento: str | None) -> str:
    """Obtiene y valida la clave para las cuentas de demostracion."""
    origen = (
        clave_argumento
        if clave_argumento is not None
        else os.environ.get(VARIABLE_ENTORNO_CLAVE, '')
    )
    clave_limpia = origen.strip()
    if len(clave_limpia) < LONGITUD_MINIMA_CLAVE:
        raise CommandError(
            'Debe proporcionar una contrasena de al menos 8 caracteres '
            f'mediante --clave o la variable {VARIABLE_ENTORNO_CLAVE}.'
        )
    return clave_limpia


def _generar_nombre_demo(semilla: int) -> str:
    """Genera un nombre completo chileno determinista para cuentas demo."""
    nombre = NOMBRES_DEMO[semilla % len(NOMBRES_DEMO)]
    paterno = APELLIDOS_PATERNOS_DEMO[(semilla * 3) % len(
        APELLIDOS_PATERNOS_DEMO
    )]
    materno = APELLIDOS_MATERNOS_DEMO[(semilla * 5) % len(
        APELLIDOS_MATERNOS_DEMO
    )]
    return f'{nombre} {paterno} {materno}'


def _obtener_origen_sede(sede: str, variante: int = 0) -> str:
    """Obtiene el punto de encuentro institucional para una sede."""
    puntos = ESTACIONAMIENTOS_POR_SEDE.get(
        sede, [ESTACIONAMIENTO_POR_DEFECTO]
    )
    return puntos[variante % len(puntos)]


def _agrupar_pasajeros_activos_por_sede(
    usuarios: dict[str, Usuario],
) -> dict[str, list[Usuario]]:
    """Agrupa pasajeros con actividad por sede preservando 9 y 10 limpios."""
    excluidos = {'demo_pasajero9', 'demo_pasajero10'}
    agrupados: dict[str, list[Usuario]] = {
        sede: [] for sede in DESTINOS_POR_SEDE
    }
    for idx in range(1, TOTAL_PASAJEROS_DEMO + 1):
        clave = f'demo_pasajero{idx}'
        if clave in excluidos:
            continue
        pasajero = usuarios[clave]
        agrupados.setdefault(pasajero.sede, []).append(pasajero)
    return agrupados


def _limpiar_datos_demo() -> None:
    """Elimina todos los registros asociados a usuarios con prefijo demo_."""
    usuarios_demo = Usuario.objects.filter(
        username__startswith=PREFIJO_DEMO
    )
    viajes_demo = Viaje.objects.filter(
        conductor__username__startswith=PREFIJO_DEMO
    )
    RegistroEventoViaje.objects.filter(viaje__in=viajes_demo).delete()
    RegistroEventoViaje.objects.filter(
        usuario_actor__in=usuarios_demo
    ).delete()
    RegistroEventoViaje.objects.filter(
        usuario_afectado__in=usuarios_demo
    ).delete()
    EvaluacionUsuario.objects.filter(viaje__in=viajes_demo).delete()
    EvaluacionUsuario.objects.filter(evaluador__in=usuarios_demo).delete()
    EvaluacionUsuario.objects.filter(evaluado__in=usuarios_demo).delete()
    HistorialCancelacionViaje.objects.filter(viaje__in=viajes_demo).delete()
    ReservaViaje.objects.filter(viaje__in=viajes_demo).delete()
    ReservaViaje.objects.filter(pasajero__in=usuarios_demo).delete()
    Alerta.objects.filter(usuario__in=usuarios_demo).delete()
    Alerta.objects.filter(viaje__in=viajes_demo).delete()
    OtorgamientoRecompensa.objects.filter(
        recompensa__nombre__startswith=PREFIJO_RECOMPENSA_DEMO
    ).delete()
    OtorgamientoRecompensa.objects.filter(usuario__in=usuarios_demo).delete()
    Recompensa.objects.filter(
        nombre__startswith=PREFIJO_RECOMPENSA_DEMO
    ).delete()
    viajes_demo.delete()
    usuarios_demo.delete()


def _poblar_catalogos_institucionales() -> None:
    """Asegura que existan las sedes y carreras institucionales base."""
    for nombre_sede in SEDES_INSTITUCIONALES:
        Sede.objects.update_or_create(
            nombre=nombre_sede,
            defaults={'activa': True},
        )
    for nombre_carrera in CARRERAS_INSTITUCIONALES:
        Carrera.objects.update_or_create(
            nombre=nombre_carrera,
            defaults={'activa': True},
        )


def _construir_conductores_cfg() -> list[
    tuple[str, str, str, str, str, str]
]:
    """Construye las 30 configuraciones de conductores (5 base + 25 extra)."""
    conductores: list[tuple[str, str, str, str, str, str]] = [
        (
            'demo_conductor1',
            'Camila Soto Vega',
            'Ingeniería en Informática',
            SEDE_CONCEPCION,
            'BCDF12',
            'Suzuki Swift Gris',
        ),
        (
            'demo_conductor2',
            'Matías Rivas Alarcón',
            'Ingeniería en Ciberseguridad',
            SEDE_CONCEPCION,
            'GHJK34',
            'Toyota Yaris Blanco',
        ),
        (
            'demo_conductor3',
            'Sebastián Lagos Muñoz',
            'Ingeniería en Automatización',
            SEDE_CONCEPCION,
            'LMNP56',
            'Hyundai Accent Azul',
        ),
        (
            'demo_conductor4',
            'Francisca Herrera Tapia',
            'Analista Programador',
            SEDE_CONCEPCION,
            'QRST78',
            'Kia Rio Rojo',
        ),
        (
            'demo_conductor5',
            'Rodrigo Morales Castro',
            'Ingeniería en Administración',
            SEDE_TEMUCO,
            'VWXY90',
            'Chevrolet Sail Plata',
        ),
    ]

    for idx in range(6, TOTAL_CONDUCTORES_DEMO + 1):
        if idx <= 20:
            sede = SEDE_CONCEPCION
        elif idx <= 23:
            sede = SEDE_SAN_PEDRO
        elif idx <= 26:
            sede = SEDE_TEMUCO
        elif idx <= 28:
            sede = SEDE_CHILLAN
        else:
            sede = SEDE_LOS_ANGELES

        offset = idx - 6
        carrera = CARRERAS_INSTITUCIONALES[
            idx % len(CARRERAS_INSTITUCIONALES)
        ]
        prefijo_pat = PREFIJOS_PATENTE_DEMO[offset]
        patente = f'{prefijo_pat}{10 + idx:02d}'
        vehiculo = VEHICULOS_DEMO[offset % len(VEHICULOS_DEMO)]
        conductores.append(
            (
                f'demo_conductor{idx}',
                _generar_nombre_demo(idx),
                carrera,
                sede,
                patente,
                vehiculo,
            )
        )
    return conductores


def _construir_pasajeros_cfg() -> list[tuple[str, str, str, str]]:
    """Construye las 69 configuraciones de pasajeros (10 base + 59 extra)."""
    pasajeros: list[tuple[str, str, str, str]] = [
        (
            'demo_pasajero1',
            'Valentina Mora Pérez',
            'Analista Programador',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero2',
            'Diego Contreras Ruiz',
            'Ingeniería en Automatización',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero3',
            'Fernanda Pino Lagos',
            'Ingeniería en Administración',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero4',
            'Nicolás Fuentes Bravo',
            'Ingeniería en Informática',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero5',
            'Javiera Figueroa Díaz',
            'Ingeniería en Ciberseguridad',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero6',
            'Tomás Valenzuela Vera',
            'Analista Programador',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero7',
            'Catalina Espinoza Ortiz',
            'Ingeniería en Administración',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero8',
            'Benjamín Castillo Silva',
            'Ingeniería en Informática',
            SEDE_CONCEPCION,
        ),
        (
            'demo_pasajero9',
            'Antonia Garrido Carrasco',
            'Ingeniería en Ciberseguridad',
            SEDE_TEMUCO,
        ),
        (
            'demo_pasajero10',
            'Martín Sepúlveda Núñez',
            'Ingeniería en Automatización',
            SEDE_CHILLAN,
        ),
    ]

    for idx in range(11, TOTAL_PASAJEROS_DEMO + 1):
        if idx <= 48:
            sede = SEDE_CONCEPCION
        elif idx <= 55:
            sede = SEDE_SAN_PEDRO
        elif idx <= 61:
            sede = SEDE_TEMUCO
        elif idx <= 65:
            sede = SEDE_CHILLAN
        else:
            sede = SEDE_LOS_ANGELES

        carrera = CARRERAS_INSTITUCIONALES[
            (idx + 2) % len(CARRERAS_INSTITUCIONALES)
        ]
        pasajeros.append(
            (
                f'demo_pasajero{idx}',
                _generar_nombre_demo(idx + 40),
                carrera,
                sede,
            )
        )
    return pasajeros


def _poblar_usuarios_demo(clave: str) -> dict[str, Usuario]:
    """Crea o actualiza las 100 cuentas de demostracion de InRuta."""
    conductores_cfg = _construir_conductores_cfg()
    pasajeros_cfg = _construir_pasajeros_cfg()
    clave_cifrada = make_password(clave)

    especificaciones: list[dict[str, Any]] = [
        {
            'username': 'demo_admin',
            'email': 'demo.admin@inacapmail.cl',
            'nombre_completo': 'Administrador Demo InRuta',
            'carrera': 'Ingeniería en Informática',
            'sede': SEDE_CONCEPCION,
            'patente': None,
            'vehiculo': None,
            'telefono': '+56980001100',
            'es_conductor': False,
            'is_staff': True,
            'is_superuser': True,
        }
    ]

    for idx, (user, nombre, carrera, sede, pat, veh) in enumerate(
        conductores_cfg, start=1
    ):
        especificaciones.append(
            {
                'username': user,
                'email': f'demo.conductor{idx}@inacapmail.cl',
                'nombre_completo': nombre,
                'carrera': carrera,
                'sede': sede,
                'patente': pat,
                'vehiculo': veh,
                'telefono': f'+569811122{idx:02d}',
                'es_conductor': True,
                'is_staff': False,
                'is_superuser': False,
            }
        )

    for idx, (user, nombre, carrera, sede) in enumerate(
        pasajeros_cfg, start=1
    ):
        especificaciones.append(
            {
                'username': user,
                'email': f'demo.pasajero{idx}@inacapmail.cl',
                'nombre_completo': nombre,
                'carrera': carrera,
                'sede': sede,
                'patente': None,
                'vehiculo': None,
                'telefono': f'+569833344{idx:02d}',
                'es_conductor': False,
                'is_staff': False,
                'is_superuser': False,
            }
        )

    usuarios: dict[str, Usuario] = {}
    for datos in especificaciones:
        username = str(datos['username'])
        usuario, _ = Usuario.objects.update_or_create(
            username=username,
            defaults={
                'email': datos['email'],
                'nombre_completo': datos['nombre_completo'],
                'carrera': datos['carrera'],
                'sede': datos['sede'],
                'patente': datos['patente'],
                'vehiculo': datos['vehiculo'],
                'telefono': datos['telefono'],
                'es_conductor': datos['es_conductor'],
                'is_staff': datos['is_staff'],
                'is_superuser': datos['is_superuser'],
                'is_active': True,
                'password': clave_cifrada,
            },
        )
        usuarios[username] = usuario
    return usuarios


def _poblar_trayectos_demo() -> dict[str, TrayectoGeografico]:
    """Crea o actualiza los 11 trayectos geograficos del escenario demo."""
    trayectos: dict[str, TrayectoGeografico] = {}
    for item in DATOS_TRAYECTOS_DEMO:
        origen = str(item['origen'])
        destino = str(item['destino'])
        trayecto, _ = TrayectoGeografico.objects.update_or_create(
            comuna_origen=origen,
            comuna_destino=destino,
            defaults={
                'distancia_km': item['distancia_km'],
                'costo_combustible_km': item['costo_combustible_km'],
                'factor_co2_kg_km': item['factor_co2_kg_km'],
                'coordenadas_origen': list(item['coords_origen']),
                'coordenadas_destino': list(item['coords_destino']),
                'activo': True,
            },
        )
        trayectos[destino] = trayecto
    return trayectos


def _limpiar_viajes_previos_demo(usuarios: dict[str, Usuario]) -> None:
    """Limpia los viajes de conductores demo para preservar idempotencia."""
    conductores = [
        u for k, u in usuarios.items() if k.startswith('demo_conductor')
    ]
    viajes_previos = Viaje.objects.filter(conductor__in=conductores)
    RegistroEventoViaje.objects.filter(viaje__in=viajes_previos).delete()
    EvaluacionUsuario.objects.filter(viaje__in=viajes_previos).delete()
    HistorialCancelacionViaje.objects.filter(
        viaje__in=viajes_previos
    ).delete()
    ReservaViaje.objects.filter(viaje__in=viajes_previos).delete()
    Alerta.objects.filter(viaje__in=viajes_previos).delete()
    viajes_previos.delete()


def _registrar_evento_con_fecha(
    viaje: Viaje,
    tipo_evento: str,
    ocurrido_en: datetime,
    actor: Usuario,
    afectado: Usuario | None = None,
    detalles: dict[str, Any] | None = None,
) -> RegistroEventoViaje:
    """Crea un RegistroEventoViaje ajustando su marca temporal."""
    evento = RegistroEventoViaje.objects.create(
        viaje=viaje,
        usuario_actor=actor,
        usuario_afectado=afectado,
        tipo_evento=tipo_evento,
        detalles=detalles or {},
    )
    RegistroEventoViaje.objects.filter(pk=evento.pk).update(
        ocurrido_en=ocurrido_en
    )
    return evento


def _poblar_oferta_activa(
    usuarios: dict[str, Usuario],
    trayectos: dict[str, TrayectoGeografico],
    fecha_hoy: date,
) -> list[Viaje]:
    """Crea 45 viajes activos hoy (38 programados, 4 iniciados, 3 en ruta)."""
    origen_conce = _obtener_origen_sede(SEDE_CONCEPCION)
    origen_temuco = _obtener_origen_sede(SEDE_TEMUCO)
    ahora = timezone.now()
    pasajeros_por_sede = _agrupar_pasajeros_activos_por_sede(usuarios)

    c1 = usuarios['demo_conductor1']
    c2 = usuarios['demo_conductor2']
    c3 = usuarios['demo_conductor3']
    c4 = usuarios['demo_conductor4']
    c5 = usuarios['demo_conductor5']

    programados_cfg: list[tuple[Usuario, str, str, time, int]] = [
        (c1, origen_conce, 'Coronel', time(21, 45), 3),
        (c2, origen_conce, 'Lota', time(21, 55), 4),
        (c3, origen_conce, 'San Pedro de la Paz', time(22, 0), 2),
        (c4, origen_conce, 'Chiguayante', time(22, 10), 3),
        (c1, origen_conce, 'Hualpén', time(22, 15), 1),
        (c2, origen_conce, 'Talcahuano', time(22, 20), 3),
        (c3, origen_conce, 'Penco', time(22, 30), 1),
        (c4, origen_conce, 'Tomé', time(22, 35), 2),
        (c1, origen_conce, 'San Pedro de la Paz', time(22, 45), 4),
        (c2, origen_conce, 'Coronel', time(22, 55), 2),
        (c3, origen_conce, 'Chiguayante', time(23, 5), 3),
        (c5, origen_temuco, 'Padre Las Casas', time(22, 15), 3),
        (c5, origen_temuco, 'Padre Las Casas', time(23, 15), 2),
    ]

    horas_extra = (
        time(21, 40),
        time(21, 50),
        time(22, 5),
        time(22, 25),
        time(22, 40),
        time(22, 50),
        time(23, 0),
        time(23, 10),
    )
    for idx_cond in range(6, TOTAL_CONDUCTORES_DEMO + 1):
        cond_extra = usuarios[f'demo_conductor{idx_cond}']
        destinos_sede = DESTINOS_POR_SEDE[cond_extra.sede]
        destino_extra = destinos_sede[idx_cond % len(destinos_sede)]
        origen_extra = _obtener_origen_sede(cond_extra.sede, idx_cond)
        hora_extra = horas_extra[idx_cond % len(horas_extra)]
        cupos_extra = 1 if idx_cond % 6 == 0 else 2 + (idx_cond % 3)
        programados_cfg.append(
            (cond_extra, origen_extra, destino_extra, hora_extra, cupos_extra)
        )

    viajes_activos: list[Viaje] = []
    eventos_creacion_prog: list[RegistroEventoViaje] = []
    for conductor, origen, destino, hora_sal, cupos in programados_cfg:
        viaje = Viaje.objects.create(
            conductor=conductor,
            origen=origen,
            destino=destino,
            hora=hora_sal,
            cupos=cupos,
            fecha=fecha_hoy,
            estado=Viaje.ESTADO_PROGRAMADO,
            trayecto=trayectos[destino],
        )
        eventos_creacion_prog.append(
            RegistroEventoViaje(
                viaje=viaje,
                usuario_actor=conductor,
                tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
                detalles={'origen': origen, 'destino': destino},
            )
        )
        viajes_activos.append(viaje)

    RegistroEventoViaje.objects.bulk_create(eventos_creacion_prog)
    RegistroEventoViaje.objects.filter(
        viaje__in=viajes_activos,
        tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
    ).update(ocurrido_en=ahora - timedelta(minutes=45))

    reservas_prog: list[tuple[int, Usuario, str, str]] = [
        (
            0,
            usuarios['demo_pasajero1'],
            ReservaViaje.Estado.RESERVADO,
            'Centro Coronel',
        ),
        (
            0,
            usuarios['demo_pasajero2'],
            ReservaViaje.Estado.PENDIENTE,
            'Boca Sur',
        ),
        (
            1,
            usuarios['demo_pasajero3'],
            ReservaViaje.Estado.RESERVADO,
            'Plaza Lota',
        ),
        (
            2,
            usuarios['demo_pasajero4'],
            ReservaViaje.Estado.PENDIENTE,
            'Candelaria',
        ),
        (
            7,
            usuarios['demo_pasajero5'],
            ReservaViaje.Estado.PENDIENTE,
            'Plaza Tomé',
        ),
        (
            7,
            usuarios['demo_pasajero6'],
            ReservaViaje.Estado.RESERVADO,
            'Bellavista',
        ),
    ]

    cursores_sede: dict[str, int] = {sede: 8 for sede in DESTINOS_POR_SEDE}
    for idx_v in range(13, len(viajes_activos)):
        if idx_v % 2 == 1:
            continue
        viaje_extra = viajes_activos[idx_v]
        sede_v = viaje_extra.conductor.sede
        candidatos = pasajeros_por_sede[sede_v]
        cantidad_res = 1 if viaje_extra.cupos == 1 else 2
        cursor_actual = cursores_sede[sede_v]
        for offset_r in range(cantidad_res):
            pas_cand = candidatos[(cursor_actual + offset_r) % len(candidatos)]
            estado_r = (
                ReservaViaje.Estado.RESERVADO
                if (idx_v + offset_r) % 2 == 0
                else ReservaViaje.Estado.PENDIENTE
            )
            reservas_prog.append(
                (
                    idx_v,
                    pas_cand,
                    estado_r,
                    f'Paradero {viaje_extra.destino}',
                )
            )
        cursores_sede[sede_v] = cursor_actual + cantidad_res

    lote_reservas_prog: list[ReservaViaje] = []
    lote_eventos_res_prog: list[RegistroEventoViaje] = []
    for idx_viaje, pasajero_obj, estado_res, bajada in reservas_prog:
        viaje_obj = viajes_activos[idx_viaje]
        lote_reservas_prog.append(
            ReservaViaje(
                viaje=viaje_obj,
                pasajero=pasajero_obj,
                punto_bajada=bajada,
                estado=estado_res,
            )
        )
        lote_eventos_res_prog.append(
            RegistroEventoViaje(
                viaje=viaje_obj,
                usuario_actor=pasajero_obj,
                usuario_afectado=pasajero_obj,
                tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
                detalles={'punto_bajada': bajada},
            )
        )
    ReservaViaje.objects.bulk_create(lote_reservas_prog)
    RegistroEventoViaje.objects.bulk_create(lote_eventos_res_prog)
    RegistroEventoViaje.objects.filter(
        viaje__in=viajes_activos,
        tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
    ).update(ocurrido_en=ahora - timedelta(minutes=25))

    # 4 viajes en ESTADO_INICIADO con pasajeros confirmados / a bordo
    t_iniciado = ahora - timedelta(minutes=12)
    iniciados_cfg: tuple[
        tuple[Usuario, str, time, tuple[str, str], str], ...
    ] = (
        (
            c4,
            'Talcahuano',
            time(22, 0),
            ('demo_pasajero1', 'demo_pasajero2'),
            'Las Salinas',
        ),
        (
            usuarios['demo_conductor8'],
            'Coronel',
            time(22, 5),
            ('demo_pasajero11', 'demo_pasajero12'),
            'Lagunillas',
        ),
        (
            usuarios['demo_conductor21'],
            'Chiguayante',
            time(22, 10),
            ('demo_pasajero49', 'demo_pasajero50'),
            'Ocho Oriente',
        ),
        (
            usuarios['demo_conductor24'],
            'Padre Las Casas',
            time(22, 15),
            ('demo_pasajero56', 'demo_pasajero57'),
            'Avenida Huichahue',
        ),
    )
    for idx_i, (cond_i, dest_i, hora_i, pas_claves, bajada_i) in enumerate(
        iniciados_cfg
    ):
        viaje_iniciado = Viaje.objects.create(
            conductor=cond_i,
            origen=_obtener_origen_sede(cond_i.sede, idx_i),
            destino=dest_i,
            hora=hora_i,
            cupos=2,
            fecha=fecha_hoy,
            estado=Viaje.ESTADO_INICIADO,
            iniciado_en=t_iniciado,
            trayecto=trayectos[dest_i],
        )
        _registrar_evento_con_fecha(
            viaje=viaje_iniciado,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=ahora - timedelta(minutes=60),
            actor=cond_i,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_iniciado,
            tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ocurrido_en=t_iniciado,
            actor=cond_i,
        )
        for pos_p, clave_p in enumerate(pas_claves):
            pas_ini = usuarios[clave_p]
            estado_ini = (
                ReservaViaje.Estado.A_BORDO
                if idx_i > 0 and pos_p == 0
                else ReservaViaje.Estado.RESERVADO
            )
            ReservaViaje.objects.create(
                viaje=viaje_iniciado,
                pasajero=pas_ini,
                punto_bajada=bajada_i,
                estado=estado_ini,
            )
            _registrar_evento_con_fecha(
                viaje=viaje_iniciado,
                tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
                ocurrido_en=ahora - timedelta(minutes=30),
                actor=pas_ini,
                afectado=pas_ini,
            )
        viajes_activos.append(viaje_iniciado)

    # 3 viajes en ESTADO_EN_VIAJE con pasajeros DESCENDIDO y RESERVADO/A_BORDO
    t_ini_ruta = ahora - timedelta(minutes=20)
    t_en_viaje = ahora - timedelta(minutes=10)
    en_viaje_cfg: tuple[
        tuple[Usuario, str, time, str, str, str, str], ...
    ] = (
        (
            c3,
            'Hualpén',
            time(21, 50),
            'demo_pasajero3',
            'Cuatro Esquinas',
            'demo_pasajero4',
            'Peñuelas',
        ),
        (
            usuarios['demo_conductor12'],
            'Tomé',
            time(21, 45),
            'demo_pasajero15',
            'Punta de Parra',
            'demo_pasajero16',
            'Centro Tomé',
        ),
        (
            usuarios['demo_conductor27'],
            'San Carlos',
            time(21, 55),
            'demo_pasajero62',
            'Acceso Norte',
            'demo_pasajero63',
            'Plaza San Carlos',
        ),
    )
    for idx_r, (
        cond_r,
        dest_r,
        hora_r,
        clave_desc,
        bajada_desc,
        clave_abordo,
        bajada_abordo,
    ) in enumerate(en_viaje_cfg):
        viaje_en_ruta = Viaje.objects.create(
            conductor=cond_r,
            origen=_obtener_origen_sede(cond_r.sede, idx_r),
            destino=dest_r,
            hora=hora_r,
            cupos=2,
            fecha=fecha_hoy,
            estado=Viaje.ESTADO_EN_VIAJE,
            iniciado_en=t_ini_ruta,
            en_viaje_en=t_en_viaje,
            trayecto=trayectos[dest_r],
        )
        _registrar_evento_con_fecha(
            viaje=viaje_en_ruta,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=ahora - timedelta(minutes=70),
            actor=cond_r,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_en_ruta,
            tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ocurrido_en=t_ini_ruta,
            actor=cond_r,
        )
        pas_desc = usuarios[clave_desc]
        ReservaViaje.objects.create(
            viaje=viaje_en_ruta,
            pasajero=pas_desc,
            punto_bajada=bajada_desc,
            estado=ReservaViaje.Estado.DESCENDIDO,
            bajado_en=ahora - timedelta(minutes=3),
        )
        _registrar_evento_con_fecha(
            viaje=viaje_en_ruta,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            ocurrido_en=ahora - timedelta(minutes=40),
            actor=pas_desc,
            afectado=pas_desc,
        )
        pas_abordo = usuarios[clave_abordo]
        estado_seg = (
            ReservaViaje.Estado.RESERVADO
            if idx_r == 0
            else ReservaViaje.Estado.A_BORDO
        )
        ReservaViaje.objects.create(
            viaje=viaje_en_ruta,
            pasajero=pas_abordo,
            punto_bajada=bajada_abordo,
            estado=estado_seg,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_en_ruta,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            ocurrido_en=ahora - timedelta(minutes=38),
            actor=pas_abordo,
            afectado=pas_abordo,
        )
        viajes_activos.append(viaje_en_ruta)

    return viajes_activos


def _poblar_historial_reciente(
    usuarios: dict[str, Usuario],
    trayectos: dict[str, TrayectoGeografico],
    fecha_hoy: date,
) -> list[Viaje]:
    """Crea 116 viajes historicos (96 term., 14 canc., 6 no realizados)."""
    conductores_todos = [
        usuarios[f'demo_conductor{i}']
        for i in range(1, TOTAL_CONDUCTORES_DEMO + 1)
    ]
    pasajeros_por_sede = _agrupar_pasajeros_activos_por_sede(usuarios)
    cursores_sede: dict[str, int] = {sede: 0 for sede in DESTINOS_POR_SEDE}

    horas_nocturnas = (
        time(22, 15),
        time(22, 25),
        time(22, 35),
        time(22, 45),
        time(22, 50),
    )

    viajes_historicos: list[Viaje] = []
    viajes_term_por_dia: dict[int, list[int]] = {}
    lote_reservas: list[ReservaViaje] = []
    lote_evaluaciones: list[EvaluacionUsuario] = []
    lote_eventos: list[RegistroEventoViaje] = []

    # 96 viajes en ESTADO_TERMINADO cubriendo los 30 conductores y las 5 sedes
    for idx in range(96):
        conductor = conductores_todos[idx % len(conductores_todos)]
        sede_cond = conductor.sede
        destinos_sede = DESTINOS_POR_SEDE[sede_cond]
        destino = destinos_sede[idx % len(destinos_sede)]
        origen = _obtener_origen_sede(sede_cond, idx)

        dias_atras = (idx % 14) + 1
        fecha_v = fecha_hoy - timedelta(days=dias_atras)
        hora_sal = horas_nocturnas[idx % len(horas_nocturnas)]

        t_ini = datetime.combine(fecha_v, hora_sal, tzinfo=ZONA_SANTIAGO)
        t_fin = datetime.combine(fecha_v, time(23, 15), tzinfo=ZONA_SANTIAGO)

        viaje = Viaje.objects.create(
            conductor=conductor,
            origen=origen,
            destino=destino,
            hora=hora_sal,
            cupos=1 + (idx % 3),
            fecha=fecha_v,
            estado=Viaje.ESTADO_TERMINADO,
            trayecto=trayectos[destino],
            iniciado_en=t_ini,
            en_viaje_en=t_ini + timedelta(minutes=5),
            terminado_en=t_fin,
        )
        viajes_term_por_dia.setdefault(dias_atras, []).append(viaje.pk)

        candidatos_sede = pasajeros_por_sede[sede_cond]
        incluye_cancelada = idx % 8 == 0
        cantidad_pas = 2 if incluye_cancelada else 2 + (idx % 2)
        cursor_sede = cursores_sede[sede_cond]

        for offset_p in range(cantidad_pas):
            pasajero = candidatos_sede[
                (cursor_sede + offset_p) % len(candidatos_sede)
            ]
            lote_reservas.append(
                ReservaViaje(
                    viaje=viaje,
                    pasajero=pasajero,
                    punto_bajada=f'Sector {destino}',
                    estado=ReservaViaje.Estado.CONFIRMADO,
                    bajado_en=t_fin - timedelta(minutes=2),
                    confirmado_en=t_fin,
                )
            )
            lote_eventos.append(
                RegistroEventoViaje(
                    viaje=viaje,
                    usuario_actor=pasajero,
                    usuario_afectado=pasajero,
                    tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
                    detalles={'destino': destino},
                )
            )
            puntaje_cond = 5 if (idx + offset_p) % 3 != 0 else 4
            puntaje_pas = 5 if (idx + offset_p) % 4 != 0 else 4
            lote_evaluaciones.append(
                EvaluacionUsuario(
                    evaluador=pasajero,
                    evaluado=conductor,
                    viaje=viaje,
                    puntuacion=puntaje_cond,
                )
            )
            lote_evaluaciones.append(
                EvaluacionUsuario(
                    evaluador=conductor,
                    evaluado=pasajero,
                    viaje=viaje,
                    puntuacion=puntaje_pas,
                )
            )

        if incluye_cancelada:
            pas_canc = candidatos_sede[
                (cursor_sede + cantidad_pas) % len(candidatos_sede)
            ]
            lote_reservas.append(
                ReservaViaje(
                    viaje=viaje,
                    pasajero=pas_canc,
                    punto_bajada=f'Entrada {destino}',
                    estado=ReservaViaje.Estado.CANCELADO,
                )
            )
            lote_eventos.append(
                RegistroEventoViaje(
                    viaje=viaje,
                    usuario_actor=pas_canc,
                    usuario_afectado=pas_canc,
                    tipo_evento=RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
                    detalles={'motivo': 'Cambio de horario vespertino'},
                )
            )
            cursores_sede[sede_cond] = cursor_sede + cantidad_pas + 1
        else:
            cursores_sede[sede_cond] = cursor_sede + cantidad_pas

        lote_eventos.append(
            RegistroEventoViaje(
                viaje=viaje,
                usuario_actor=conductor,
                tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            )
        )
        lote_eventos.append(
            RegistroEventoViaje(
                viaje=viaje,
                usuario_actor=conductor,
                tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            )
        )
        if idx % 6 == 0:
            lote_eventos.append(
                RegistroEventoViaje(
                    viaje=viaje,
                    usuario_actor=conductor,
                    tipo_evento=RegistroEventoViaje.EVENTO_RETRASO,
                    detalles={'minutos_retraso': 8 + ((idx % 5) * 2)},
                )
            )
        lote_eventos.append(
            RegistroEventoViaje(
                viaje=viaje,
                usuario_actor=conductor,
                tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
            )
        )
        viajes_historicos.append(viaje)

    ReservaViaje.objects.bulk_create(lote_reservas)
    EvaluacionUsuario.objects.bulk_create(lote_evaluaciones)
    RegistroEventoViaje.objects.bulk_create(lote_eventos)

    for dias_atras, ids_dia in viajes_term_por_dia.items():
        fecha_dia = fecha_hoy - timedelta(days=dias_atras)
        t_crea_d = datetime.combine(
            fecha_dia, time(21, 50), tzinfo=ZONA_SANTIAGO
        )
        t_res_d = datetime.combine(
            fecha_dia, time(22, 5), tzinfo=ZONA_SANTIAGO
        )
        t_ini_d = datetime.combine(
            fecha_dia, time(22, 30), tzinfo=ZONA_SANTIAGO
        )
        t_fin_d = datetime.combine(
            fecha_dia, time(23, 15), tzinfo=ZONA_SANTIAGO
        )
        Viaje.objects.filter(pk__in=ids_dia).update(creado_en=t_crea_d)
        ReservaViaje.objects.filter(viaje_id__in=ids_dia).update(
            creado_en=t_res_d
        )
        RegistroEventoViaje.objects.filter(
            viaje_id__in=ids_dia,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        ).update(ocurrido_en=t_crea_d)
        RegistroEventoViaje.objects.filter(
            viaje_id__in=ids_dia,
            tipo_evento__in=(
                RegistroEventoViaje.EVENTO_RESERVA,
                RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            ),
        ).update(ocurrido_en=t_res_d)
        RegistroEventoViaje.objects.filter(
            viaje_id__in=ids_dia,
            tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
        ).update(ocurrido_en=t_ini_d)
        RegistroEventoViaje.objects.filter(
            viaje_id__in=ids_dia,
            tipo_evento=RegistroEventoViaje.EVENTO_RETRASO,
        ).update(ocurrido_en=t_ini_d + timedelta(minutes=10))
        RegistroEventoViaje.objects.filter(
            viaje_id__in=ids_dia,
            tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
        ).update(ocurrido_en=t_fin_d)

    # 14 viajes en ESTADO_CANCELADO (7 con penalizacion y 7 sin penalizacion)
    for idx_c in range(14):
        dias_c = (idx_c % 14) + 1
        fecha_c = fecha_hoy - timedelta(days=dias_c)
        cond_c = conductores_todos[(idx_c * 2) % len(conductores_todos)]
        destinos_c = DESTINOS_POR_SEDE[cond_c.sede]
        dest_c = destinos_c[idx_c % len(destinos_c)]
        penalizado = idx_c < 7

        t_crea_c = datetime.combine(
            fecha_c, time(22, 15), tzinfo=ZONA_SANTIAGO
        )
        t_canc = datetime.combine(
            fecha_c, time(22, 40), tzinfo=ZONA_SANTIAGO
        )
        viaje_c = Viaje.objects.create(
            conductor=cond_c,
            origen=_obtener_origen_sede(cond_c.sede, idx_c),
            destino=dest_c,
            hora=time(22, 45),
            cupos=3,
            fecha=fecha_c,
            estado=Viaje.ESTADO_CANCELADO,
            trayecto=trayectos[dest_c],
            cancelado_en=t_canc,
            motivo_cancelacion='Cancelación registrada en historial demo',
        )
        Viaje.objects.filter(pk=viaje_c.pk).update(creado_en=t_crea_c)
        hist = HistorialCancelacionViaje.objects.create(
            viaje=viaje_c,
            actor=cond_c,
            es_conductor=True,
            motivo='Imprevisto operacional antes de salida',
            detalles='Registro de auditoría de cancelación demo.',
            estado_anterior=(
                Viaje.ESTADO_INICIADO
                if penalizado
                else Viaje.ESTADO_PROGRAMADO
            ),
            penalizacion_aplicada=penalizado,
            tiempo_anticipacion_minutos=5 if penalizado else 90,
        )
        HistorialCancelacionViaje.objects.filter(pk=hist.pk).update(
            fecha_cancelacion=t_canc
        )
        _registrar_evento_con_fecha(
            viaje=viaje_c,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=t_crea_c,
            actor=cond_c,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_c,
            tipo_evento=RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
            ocurrido_en=t_canc,
            actor=cond_c,
        )
        if penalizado:
            _registrar_evento_con_fecha(
                viaje=viaje_c,
                tipo_evento=RegistroEventoViaje.EVENTO_SANCION,
                ocurrido_en=t_canc,
                actor=cond_c,
                afectado=cond_c,
                detalles={'motivo': 'Cancelación tardía con viaje iniciado'},
            )
        viajes_historicos.append(viaje_c)

    # 6 viajes en ESTADO_NO_REALIZADO
    for idx_nr in range(6):
        fecha_nr = fecha_hoy - timedelta(days=2 + (idx_nr * 2))
        cond_nr = conductores_todos[(idx_nr * 5) % len(conductores_todos)]
        destinos_nr = DESTINOS_POR_SEDE[cond_nr.sede]
        dest_nr = destinos_nr[(idx_nr + 2) % len(destinos_nr)]
        t_crea_nr = datetime.combine(
            fecha_nr, time(22, 20), tzinfo=ZONA_SANTIAGO
        )
        viaje_nr = Viaje.objects.create(
            conductor=cond_nr,
            origen=_obtener_origen_sede(cond_nr.sede, idx_nr),
            destino=dest_nr,
            hora=time(23, 0),
            cupos=2,
            fecha=fecha_nr,
            estado=Viaje.ESTADO_NO_REALIZADO,
            trayecto=trayectos[dest_nr],
        )
        Viaje.objects.filter(pk=viaje_nr.pk).update(creado_en=t_crea_nr)
        _registrar_evento_con_fecha(
            viaje=viaje_nr,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=t_crea_nr,
            actor=cond_nr,
        )
        viajes_historicos.append(viaje_nr)

    return viajes_historicos


def _hash_demo_alerta(usuario_id: int, clave_unica: str) -> str:
    """Genera un digest SHA-256 determinista para alertas de demostracion."""
    base = f'demo_alerta:{usuario_id}:{clave_unica}'
    return hashlib.sha256(base.encode('utf-8')).hexdigest()


def _poblar_alertas_y_recompensas(
    usuarios: dict[str, Usuario],
    viajes_activos: list[Viaje],
    fecha_hoy: date,
) -> int:
    """Crea 100 alertas, 2 recompensas activas y 10 otorgamientos demo."""
    destinatarios: list[Usuario] = [
        usuarios[f'demo_conductor{i}']
        for i in range(1, TOTAL_CONDUCTORES_DEMO + 1)
    ]
    for idx_p in range(1, TOTAL_PASAJEROS_DEMO + 1):
        if idx_p in (9, 10):
            continue
        destinatarios.append(usuarios[f'demo_pasajero{idx_p}'])
    destinatarios.extend(
        [
            usuarios['demo_conductor1'],
            usuarios['demo_pasajero1'],
            usuarios['demo_pasajero2'],
        ]
    )

    tipos_ciclo = (
        ('solicitud_reserva', PRIORIDAD_ALERTA_ALTA, 'Nueva solicitud'),
        ('nuevo_viaje', PRIORIDAD_ALERTA_MEDIA, 'Nuevo viaje publicado'),
        ('reserva_aceptada', PRIORIDAD_ALERTA_MEDIA, 'Reserva confirmada'),
        ('viaje_iniciado', PRIORIDAD_ALERTA_ALTA, 'Viaje iniciado en sede'),
        ('viaje_terminado', PRIORIDAD_ALERTA_MEDIA, 'Viaje finalizado'),
    )

    total_alertas = 0
    for idx, usuario in enumerate(destinatarios):
        viaje_asociado = viajes_activos[idx % len(viajes_activos)]
        tipo, prioridad, titulo_base = tipos_ciclo[idx % len(tipos_ciclo)]
        hash_dedup = _hash_demo_alerta(usuario.id, f'alerta_demo_{idx}')
        Alerta.objects.update_or_create(
            usuario=usuario,
            hash_deduplicacion=hash_dedup,
            defaults={
                'titulo': f'{titulo_base} hacia {viaje_asociado.destino}',
                'mensaje': (
                    f'Notificación operativa del viaje con destino '
                    f'{viaje_asociado.destino} a las {viaje_asociado.hora}.'
                ),
                'viaje': viaje_asociado,
                'tipo': tipo,
                'prioridad': prioridad,
                'leida': (idx % 2 == 1),
            },
        )
        total_alertas += 1

    recompensas_cfg: tuple[dict[str, Any], ...] = (
        {
            'nombre': f'{PREFIJO_RECOMPENSA_DEMO} Descuento Combustible',
            'socio_comercial': 'Copec Estudiantil',
            'descripcion': 'Reconocimiento a conductores colaboradores.',
            'beneficio': '15% de descuento en carga de combustible',
            'reputacion_minima': Decimal('4.20'),
            'viajes_completados_minimos': 3,
            'evaluaciones_minimas': 3,
        },
        {
            'nombre': f'{PREFIJO_RECOMPENSA_DEMO} Café Casino INACAP',
            'socio_comercial': 'Cafetería Sede',
            'descripcion': 'Reconocimiento a la comunidad activa de InRuta.',
            'beneficio': 'Café + snack sin costo en jornada vespertina',
            'reputacion_minima': Decimal('4.00'),
            'viajes_completados_minimos': 3,
            'evaluaciones_minimas': 3,
        },
    )
    recompensas_creadas: list[Recompensa] = []
    for item in recompensas_cfg:
        recompensa_obj, _ = Recompensa.objects.update_or_create(
            nombre=str(item['nombre']),
            defaults={
                'socio_comercial': item['socio_comercial'],
                'descripcion': item['descripcion'],
                'beneficio': item['beneficio'],
                'vigente_desde': fecha_hoy - timedelta(days=30),
                'vigente_hasta': fecha_hoy + timedelta(days=60),
                'reputacion_minima': item['reputacion_minima'],
                'viajes_completados_minimos': (
                    item['viajes_completados_minimos']
                ),
                'evaluaciones_minimas': item['evaluaciones_minimas'],
                'activa': True,
            },
        )
        recompensas_creadas.append(recompensa_obj)

    expiracion_demo = datetime.combine(
        fecha_hoy + timedelta(days=30), time(23, 59), tzinfo=ZONA_SANTIAGO
    )
    for idx_ot in range(1, 6):
        OtorgamientoRecompensa.objects.update_or_create(
            recompensa=recompensas_creadas[0],
            usuario=usuarios[f'demo_conductor{idx_ot}'],
            defaults={
                'expira_en': expiracion_demo,
                'puntuacion_ranking': Decimal('4.85'),
                'viajes_completados': 4,
                'evaluaciones_validas': 8,
                'estado': (
                    OtorgamientoRecompensa.ESTADO_UTILIZADA
                    if idx_ot == 1
                    else OtorgamientoRecompensa.ESTADO_OTORGADA
                ),
            },
        )
        OtorgamientoRecompensa.objects.update_or_create(
            recompensa=recompensas_creadas[1],
            usuario=usuarios[f'demo_pasajero{idx_ot}'],
            defaults={
                'expira_en': expiracion_demo,
                'puntuacion_ranking': Decimal('4.75'),
                'viajes_completados': 4,
                'evaluaciones_validas': 4,
                'estado': OtorgamientoRecompensa.ESTADO_OTORGADA,
            },
        )

    return total_alertas


class Command(BaseCommand):
    """Puebla de forma idempotente el escenario de demostracion de InRuta."""

    help = (
        'Puebla 100 usuarios demo, trayectos, viajes activos, historial y '
        'alertas de demostracion para InRuta.'
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Registra las opciones CLI del comando."""
        parser.add_argument(
            '--clave',
            type=str,
            default=None,
            help=(
                'Contrasena para las cuentas demo (o definir variable '
                f'de entorno {VARIABLE_ENTORNO_CLAVE}).'
            ),
        )
        parser.add_argument(
            '--reiniciar',
            action='store_true',
            help=(
                'Elimina previamente todos los registros asociados a '
                'cuentas con prefijo demo_ antes de poblar.'
            ),
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Ejecuta el poblamiento transaccional del escenario demo."""
        clave = _obtener_clave_demo(options.get('clave'))
        reiniciar = bool(options.get('reiniciar'))
        fecha_hoy = timezone.localdate()

        with transaction.atomic():
            if reiniciar:
                _limpiar_datos_demo()
                self.stdout.write(
                    'Registros previos con prefijo demo_ eliminados.'
                )

            _poblar_catalogos_institucionales()
            usuarios = _poblar_usuarios_demo(clave)
            trayectos = _poblar_trayectos_demo()
            _limpiar_viajes_previos_demo(usuarios)
            viajes_activos = _poblar_oferta_activa(
                usuarios, trayectos, fecha_hoy
            )
            viajes_historicos = _poblar_historial_reciente(
                usuarios, trayectos, fecha_hoy
            )
            total_alertas = _poblar_alertas_y_recompensas(
                usuarios, viajes_activos, fecha_hoy
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Escenario demo poblado exitosamente: '
                f'{len(usuarios)} usuarios, '
                f'{len(trayectos)} trayectos, '
                f'{len(viajes_activos)} viajes activos hoy, '
                f'{len(viajes_historicos)} viajes historicos y '
                f'{total_alertas} alertas.'
            )
        )
