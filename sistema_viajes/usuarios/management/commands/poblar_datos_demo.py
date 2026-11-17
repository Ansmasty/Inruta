"""Comando idempotente para poblar datos de demostracion en InRuta."""
from __future__ import annotations

from argparse import ArgumentParser
from datetime import date, datetime, time, timedelta
from decimal import Decimal
import hashlib
import os
from typing import Any
from zoneinfo import ZoneInfo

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
from reputacion.models import EvaluacionUsuario, Recompensa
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
SEDE_TEMUCO: str = 'Temuco'
SEDE_CHILLAN: str = 'Chillán'
ZONA_SANTIAGO = ZoneInfo('America/Santiago')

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


def _poblar_usuarios_demo(clave: str) -> dict[str, Usuario]:
    """Crea o actualiza las 16 cuentas de demostracion de InRuta."""
    conductores_cfg: tuple[tuple[str, str, str, str, str, str], ...] = (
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
    )

    pasajeros_cfg: tuple[tuple[str, str, str, str], ...] = (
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
    )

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
                'telefono': f'+5698111220{idx}',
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
            },
        )
        usuario.set_password(clave)
        usuario.save(update_fields=['password'])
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
    """Crea 15 viajes activos hoy (13 programados, 1 iniciado, 1 en viaje)."""
    origen_conce = ESTACIONAMIENTOS_POR_SEDE.get(
        SEDE_CONCEPCION, [ESTACIONAMIENTO_POR_DEFECTO]
    )[0]
    origen_temuco = ESTACIONAMIENTOS_POR_SEDE.get(
        SEDE_TEMUCO, [ESTACIONAMIENTO_POR_DEFECTO]
    )[0]
    ahora = timezone.now()

    c1 = usuarios['demo_conductor1']
    c2 = usuarios['demo_conductor2']
    c3 = usuarios['demo_conductor3']
    c4 = usuarios['demo_conductor4']
    c5 = usuarios['demo_conductor5']

    programados_cfg: tuple[tuple[Usuario, str, str, time, int], ...] = (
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
    )

    viajes_activos: list[Viaje] = []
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
        _registrar_evento_con_fecha(
            viaje=viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=ahora - timedelta(minutes=45),
            actor=conductor,
            detalles={'origen': origen, 'destino': destino},
        )
        viajes_activos.append(viaje)

    # Reservas en 4 de los 13 viajes programados (pasajeros 1 a 6)
    reservas_prog: tuple[tuple[int, str, str, str], ...] = (
        (0, 'demo_pasajero1', ReservaViaje.Estado.RESERVADO, 'Centro Coronel'),
        (0, 'demo_pasajero2', ReservaViaje.Estado.PENDIENTE, 'Boca Sur'),
        (1, 'demo_pasajero3', ReservaViaje.Estado.RESERVADO, 'Plaza Lota'),
        (2, 'demo_pasajero4', ReservaViaje.Estado.PENDIENTE, 'Candelaria'),
        (7, 'demo_pasajero5', ReservaViaje.Estado.PENDIENTE, 'Plaza Tomé'),
        (7, 'demo_pasajero6', ReservaViaje.Estado.RESERVADO, 'Bellavista'),
    )
    for idx_viaje, clave_pas, estado_res, bajada in reservas_prog:
        viaje_obj = viajes_activos[idx_viaje]
        pasajero_obj = usuarios[clave_pas]
        ReservaViaje.objects.create(
            viaje=viaje_obj,
            pasajero=pasajero_obj,
            punto_bajada=bajada,
            estado=estado_res,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_obj,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            ocurrido_en=ahora - timedelta(minutes=25),
            actor=pasajero_obj,
            afectado=pasajero_obj,
            detalles={'punto_bajada': bajada},
        )

    # Viaje 14: ESTADO_INICIADO con 2 pasajeros en RESERVADO
    t_iniciado = ahora - timedelta(minutes=12)
    viaje_iniciado = Viaje.objects.create(
        conductor=c4,
        origen=origen_conce,
        destino='Talcahuano',
        hora=time(22, 0),
        cupos=2,
        fecha=fecha_hoy,
        estado=Viaje.ESTADO_INICIADO,
        iniciado_en=t_iniciado,
        trayecto=trayectos['Talcahuano'],
    )
    _registrar_evento_con_fecha(
        viaje=viaje_iniciado,
        tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        ocurrido_en=ahora - timedelta(minutes=60),
        actor=c4,
    )
    _registrar_evento_con_fecha(
        viaje=viaje_iniciado,
        tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
        ocurrido_en=t_iniciado,
        actor=c4,
    )
    for clave_p in ('demo_pasajero1', 'demo_pasajero2'):
        pas_ini = usuarios[clave_p]
        ReservaViaje.objects.create(
            viaje=viaje_iniciado,
            pasajero=pas_ini,
            punto_bajada='Las Salinas',
            estado=ReservaViaje.Estado.RESERVADO,
        )
        _registrar_evento_con_fecha(
            viaje=viaje_iniciado,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            ocurrido_en=ahora - timedelta(minutes=30),
            actor=pas_ini,
            afectado=pas_ini,
        )
    viajes_activos.append(viaje_iniciado)

    # Viaje 15: ESTADO_EN_VIAJE con 1 DESCENDIDO y 1 RESERVADO
    t_ini_ruta = ahora - timedelta(minutes=20)
    t_en_viaje = ahora - timedelta(minutes=10)
    viaje_en_ruta = Viaje.objects.create(
        conductor=c3,
        origen=origen_conce,
        destino='Hualpén',
        hora=time(21, 50),
        cupos=2,
        fecha=fecha_hoy,
        estado=Viaje.ESTADO_EN_VIAJE,
        iniciado_en=t_ini_ruta,
        en_viaje_en=t_en_viaje,
        trayecto=trayectos['Hualpén'],
    )
    _registrar_evento_con_fecha(
        viaje=viaje_en_ruta,
        tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        ocurrido_en=ahora - timedelta(minutes=70),
        actor=c3,
    )
    _registrar_evento_con_fecha(
        viaje=viaje_en_ruta,
        tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
        ocurrido_en=t_ini_ruta,
        actor=c3,
    )
    pas_desc = usuarios['demo_pasajero3']
    ReservaViaje.objects.create(
        viaje=viaje_en_ruta,
        pasajero=pas_desc,
        punto_bajada='Cuatro Esquinas',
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
    pas_abordo = usuarios['demo_pasajero4']
    ReservaViaje.objects.create(
        viaje=viaje_en_ruta,
        pasajero=pas_abordo,
        punto_bajada='Peñuelas',
        estado=ReservaViaje.Estado.RESERVADO,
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
    """Crea 32 viajes historicos en 14 dias (26 term., 4 canc., 2 no real.)."""
    origen_conce = ESTACIONAMIENTOS_POR_SEDE.get(
        SEDE_CONCEPCION, [ESTACIONAMIENTO_POR_DEFECTO]
    )[0]
    origen_temuco = ESTACIONAMIENTOS_POR_SEDE.get(
        SEDE_TEMUCO, [ESTACIONAMIENTO_POR_DEFECTO]
    )[0]

    conds_conce = [
        usuarios['demo_conductor1'],
        usuarios['demo_conductor2'],
        usuarios['demo_conductor3'],
        usuarios['demo_conductor4'],
    ]
    cond_temuco = usuarios['demo_conductor5']
    pasajeros_conce = [
        usuarios[f'demo_pasajero{i}'] for i in range(1, 9)
    ]

    destinos_conce = (
        'Coronel',
        'Lota',
        'San Pedro de la Paz',
        'Chiguayante',
        'Hualpén',
        'Talcahuano',
        'Penco',
        'Tomé',
    )
    horas_nocturnas = (
        time(22, 15),
        time(22, 25),
        time(22, 35),
        time(22, 45),
        time(22, 50),
    )

    viajes_historicos: list[Viaje] = []

    # 26 viajes en ESTADO_TERMINADO (22 Concepcion + 4 Temuco)
    for idx in range(26):
        es_temuco = idx >= 22
        dias_atras = (idx % 14) + 1
        fecha_v = fecha_hoy - timedelta(days=dias_atras)
        hora_sal = horas_nocturnas[idx % len(horas_nocturnas)]

        if es_temuco:
            conductor = cond_temuco
            origen = origen_temuco
            destino = 'Padre Las Casas'
        else:
            conductor = conds_conce[idx % len(conds_conce)]
            origen = origen_conce
            destino = destinos_conce[idx % len(destinos_conce)]

        t_crea = datetime.combine(
            fecha_v, time(22, 15), tzinfo=ZONA_SANTIAGO
        )
        t_res = datetime.combine(
            fecha_v, time(22, 25), tzinfo=ZONA_SANTIAGO
        )
        t_ini = datetime.combine(
            fecha_v, hora_sal, tzinfo=ZONA_SANTIAGO
        )
        t_fin = datetime.combine(
            fecha_v, time(23, 10), tzinfo=ZONA_SANTIAGO
        )

        viaje = Viaje.objects.create(
            conductor=conductor,
            origen=origen,
            destino=destino,
            hora=hora_sal,
            cupos=1 + (idx % 2),
            fecha=fecha_v,
            estado=Viaje.ESTADO_TERMINADO,
            trayecto=trayectos[destino],
            iniciado_en=t_ini,
            en_viaje_en=t_ini + timedelta(minutes=5),
            terminado_en=t_fin,
        )
        Viaje.objects.filter(pk=viaje.pk).update(creado_en=t_crea)

        cantidad_pas = (idx % 3) + 1
        for offset_p in range(cantidad_pas):
            pasajero = pasajeros_conce[(idx + offset_p) % len(pasajeros_conce)]
            reserva = ReservaViaje.objects.create(
                viaje=viaje,
                pasajero=pasajero,
                punto_bajada=f'Sector {destino}',
                estado=ReservaViaje.Estado.CONFIRMADO,
                bajado_en=t_fin - timedelta(minutes=2),
                confirmado_en=t_fin,
            )
            ReservaViaje.objects.filter(pk=reserva.pk).update(
                creado_en=t_res
            )
            _registrar_evento_con_fecha(
                viaje=viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
                ocurrido_en=t_res,
                actor=pasajero,
                afectado=pasajero,
            )
            EvaluacionUsuario.objects.create(
                evaluador=pasajero,
                evaluado=conductor,
                viaje=viaje,
                puntuacion=5 if (idx + offset_p) % 3 != 0 else 4,
            )
            EvaluacionUsuario.objects.create(
                evaluador=conductor,
                evaluado=pasajero,
                viaje=viaje,
                puntuacion=5,
            )

        _registrar_evento_con_fecha(
            viaje=viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
            ocurrido_en=t_crea,
            actor=conductor,
        )
        _registrar_evento_con_fecha(
            viaje=viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ocurrido_en=t_ini,
            actor=conductor,
        )
        if idx < 4:
            _registrar_evento_con_fecha(
                viaje=viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_RETRASO,
                ocurrido_en=t_ini + timedelta(minutes=10),
                actor=conductor,
                detalles={'minutos_retraso': 8 + (idx * 2)},
            )
        _registrar_evento_con_fecha(
            viaje=viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
            ocurrido_en=t_fin,
            actor=conductor,
        )
        viajes_historicos.append(viaje)

    # 4 viajes en ESTADO_CANCELADO (2 con penalizacion, 2 sin penalizacion)
    for idx_c in range(4):
        dias_c = (idx_c * 3) + 2
        fecha_c = fecha_hoy - timedelta(days=dias_c)
        cond_c = conds_conce[idx_c]
        dest_c = destinos_conce[idx_c]
        penalizado = idx_c < 2
        t_crea_c = datetime.combine(
            fecha_c, time(22, 15), tzinfo=ZONA_SANTIAGO
        )
        t_canc = datetime.combine(
            fecha_c, time(22, 40), tzinfo=ZONA_SANTIAGO
        )
        viaje_c = Viaje.objects.create(
            conductor=cond_c,
            origen=origen_conce,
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
        viajes_historicos.append(viaje_c)

    # 2 viajes en ESTADO_NO_REALIZADO
    for idx_nr in range(2):
        fecha_nr = fecha_hoy - timedelta(days=5 + (idx_nr * 4))
        cond_nr = conds_conce[idx_nr]
        dest_nr = destinos_conce[idx_nr + 4]
        t_crea_nr = datetime.combine(
            fecha_nr, time(22, 20), tzinfo=ZONA_SANTIAGO
        )
        viaje_nr = Viaje.objects.create(
            conductor=cond_nr,
            origen=origen_conce,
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
    """Crea 16 alertas (leidas y no leidas) y 2 recompensas activas."""
    destinatarios = [
        usuarios['demo_conductor1'],
        usuarios['demo_conductor2'],
        usuarios['demo_conductor3'],
        usuarios['demo_conductor4'],
        usuarios['demo_conductor5'],
        usuarios['demo_pasajero1'],
        usuarios['demo_pasajero2'],
        usuarios['demo_pasajero3'],
        usuarios['demo_pasajero4'],
        usuarios['demo_pasajero5'],
        usuarios['demo_pasajero6'],
        usuarios['demo_pasajero7'],
        usuarios['demo_pasajero8'],
        usuarios['demo_pasajero1'],
        usuarios['demo_pasajero2'],
        usuarios['demo_conductor1'],
    ]

    tipos_ciclo = (
        ('solicitud_reserva', PRIORIDAD_ALERTA_ALTA, 'Nueva solicitud'),
        ('nuevo_viaje', PRIORIDAD_ALERTA_MEDIA, 'Nuevo viaje publicado'),
        ('reserva_aceptada', PRIORIDAD_ALERTA_MEDIA, 'Reserva confirmada'),
        ('viaje_iniciado', PRIORIDAD_ALERTA_ALTA, 'Viaje iniciado en sede'),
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
    for item in recompensas_cfg:
        Recompensa.objects.update_or_create(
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

    return total_alertas


class Command(BaseCommand):
    """Puebla de forma idempotente el escenario de demostracion de InRuta."""

    help = (
        'Puebla usuarios, trayectos, viajes activos, historial y alertas '
        'de demostracion para InRuta.'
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
