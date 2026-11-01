"""Conjunto de datos determinista para reportes, ranking y panel (Fase 3)."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from ..models import (
    EvaluacionUsuario,
    Recompensa,
    RegistroEventoViaje,
    ReservaViaje,
    TrayectoGeografico,
    Usuario,
    Viaje,
)
from .utilidades import crear_conductor, crear_reserva, crear_usuario

ZONA_SANTIAGO = ZoneInfo('America/Santiago')
FECHA_DIA_1 = date(2026, 10, 5)
FECHA_DIA_2 = date(2026, 10, 6)
MOMENTO_FIJO_SANTIAGO = datetime(2026, 10, 5, 12, 0, 0, tzinfo=ZONA_SANTIAGO)


def instante_chileno(
    anio: int,
    mes: int,
    dia: int,
    hora: int,
    minuto: int,
    segundo: int = 0,
) -> datetime:
    """Construye un datetime con zona horaria America/Santiago."""
    return datetime(
        anio, mes, dia, hora, minuto, segundo, tzinfo=ZONA_SANTIAGO
    )


def crear_evento_fijo(
    viaje: Viaje | None,
    tipo_evento: str,
    ocurrido_en: datetime,
    actor: Usuario | None = None,
    afectado: Usuario | None = None,
    detalles: dict[str, object] | None = None,
) -> RegistroEventoViaje:
    """Crea un RegistroEventoViaje y fuerza su ocurrido_en exacto en BD."""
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
    evento.refresh_from_db()
    return evento


@dataclass
class EscenarioPanelDeterminista:
    """Contenedor tipado con todas las entidades del escenario de Fase 3."""

    administrador: Usuario
    superadministrador: Usuario
    conductor_concepcion: Usuario
    conductor_temuco: Usuario
    pasajero_1: Usuario
    pasajero_2: Usuario
    pasajero_3: Usuario
    trayecto_concepcion_coronel: TrayectoGeografico
    trayecto_concepcion_talcahuano: TrayectoGeografico
    trayecto_temuco_padre_las_casas: TrayectoGeografico
    viaje_terminado_1: Viaje
    viaje_terminado_2: Viaje
    viaje_terminado_3: Viaje
    viaje_terminado_temuco: Viaje
    viaje_activo_sin_reservas: Viaje
    viaje_cancelado: Viaje
    viaje_no_realizado: Viaje
    viaje_activo_con_demanda: Viaje
    recompensa_activa: Recompensa
    recompensa_inactiva: Recompensa
    recompensa_futura: Recompensa
    recompensa_expirada: Recompensa


def construir_escenario_panel() -> EscenarioPanelDeterminista:
    """Puebla un escenario determinista completo para metricas y reportes.

    Incluye:
    - 2 sedes ('Concepción-Talcahuano' y 'Temuco').
    - Trayectos geograficos con distancia, factor CO2 y costo combustible.
    - Viajes terminados, activos (con y sin reservas), cancelado y no
      realizado.
    - Fechas en el limite del dia chileno (23:59 del 05-oct y 00:00 del
      06-oct).
    - Evaluaciones cruzadas entre participantes de viajes terminados y en
      viajes cancelados/no realizados (que no deben contar).
    """
    administrador = crear_usuario(
        username='admin_panel',
        nombre_completo='Administrador Panel',
        sede='Concepción-Talcahuano',
        is_staff=True,
    )
    superadministrador = crear_usuario(
        username='superadmin_panel',
        nombre_completo='Super Administrador',
        sede='Concepción-Talcahuano',
        is_staff=True,
        is_superuser=True,
    )
    conductor_concepcion = crear_conductor(
        username='cond_conce_panel',
        nombre_completo='Conductor Concepcion',
        sede='Concepción-Talcahuano',
    )
    conductor_temuco = crear_conductor(
        username='cond_temuco_panel',
        nombre_completo='Conductor Temuco',
        sede='Temuco',
    )
    pasajero_1 = crear_usuario(
        username='pas1_panel',
        nombre_completo='Pasajero Uno Panel',
        sede='Concepción-Talcahuano',
    )
    pasajero_2 = crear_usuario(
        username='pas2_panel',
        nombre_completo='Pasajero Dos Panel',
        sede='Concepción-Talcahuano',
    )
    pasajero_3 = crear_usuario(
        username='pas3_panel',
        nombre_completo='Pasajero Tres Panel',
        sede='Temuco',
    )

    trayecto_concepcion_coronel = TrayectoGeografico.objects.create(
        comuna_origen='Concepcion',
        comuna_destino='Coronel',
        distancia_km=Decimal('25.00'),
        costo_combustible_km=Decimal('100.0000'),
        factor_co2_kg_km=Decimal('0.2000'),
    )
    trayecto_concepcion_talcahuano = TrayectoGeografico.objects.create(
        comuna_origen='Concepcion',
        comuna_destino='Talcahuano',
        distancia_km=Decimal('15.00'),
        costo_combustible_km=Decimal('80.0000'),
        factor_co2_kg_km=Decimal('0.1500'),
    )
    trayecto_temuco_padre_las_casas = TrayectoGeografico.objects.create(
        comuna_origen='Temuco',
        comuna_destino='Padre Las Casas',
        distancia_km=Decimal('10.00'),
        costo_combustible_km=Decimal('90.0000'),
        factor_co2_kg_km=Decimal('0.1800'),
    )

    t_dia1_manana = instante_chileno(2026, 10, 5, 8, 0)
    t_dia1_borde_fin = instante_chileno(2026, 10, 5, 23, 59)
    t_dia2_borde_ini = instante_chileno(2026, 10, 6, 0, 0)
    t_dia2_tarde = instante_chileno(2026, 10, 6, 18, 30)

    # 1. Viaje terminado 1 (Concepcion -> Coronel, dia 1)
    viaje_terminado_1 = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Coronel',
        hora='08:00',
        cupos=2,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_TERMINADO,
        trayecto=trayecto_concepcion_coronel,
        terminado_en=t_dia1_manana,
    )
    Viaje.objects.filter(pk=viaje_terminado_1.pk).update(
        creado_en=t_dia1_manana
    )
    crear_reserva(
        viaje_terminado_1, pasajero_1, estado=ReservaViaje.Estado.CONFIRMADO
    )
    crear_reserva(
        viaje_terminado_1, pasajero_2, estado=ReservaViaje.Estado.CONFIRMADO
    )
    crear_evento_fijo(
        viaje_terminado_1,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_manana,
        actor=conductor_concepcion,
    )
    crear_evento_fijo(
        viaje_terminado_1,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_manana,
        actor=pasajero_1,
        afectado=pasajero_1,
    )
    crear_evento_fijo(
        viaje_terminado_1,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_manana,
        actor=pasajero_2,
        afectado=pasajero_2,
    )
    crear_evento_fijo(
        viaje_terminado_1,
        RegistroEventoViaje.EVENTO_TERMINO,
        t_dia1_borde_fin,
        actor=conductor_concepcion,
    )

    # 2. Viaje terminado 2 (Concepcion -> Coronel, creado 23:59 dia 1,
    # terminado 00:00 dia 2: prueba de borde de zona horaria)
    viaje_terminado_2 = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Coronel',
        hora='18:00',
        cupos=3,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_TERMINADO,
        trayecto=trayecto_concepcion_coronel,
        terminado_en=t_dia2_borde_ini,
    )
    Viaje.objects.filter(pk=viaje_terminado_2.pk).update(
        creado_en=t_dia1_borde_fin
    )
    crear_reserva(
        viaje_terminado_2, pasajero_1, estado=ReservaViaje.Estado.CONFIRMADO
    )
    crear_evento_fijo(
        viaje_terminado_2,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_borde_fin,
        actor=conductor_concepcion,
    )
    crear_evento_fijo(
        viaje_terminado_2,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_borde_fin,
        actor=pasajero_1,
        afectado=pasajero_1,
    )
    crear_evento_fijo(
        viaje_terminado_2,
        RegistroEventoViaje.EVENTO_TERMINO,
        t_dia2_borde_ini,
        actor=conductor_concepcion,
    )

    # 3. Viaje terminado 3 (Concepcion -> Talcahuano, dia 2)
    viaje_terminado_3 = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Talcahuano',
        hora='09:00',
        cupos=1,
        fecha=FECHA_DIA_2,
        estado=Viaje.ESTADO_TERMINADO,
        trayecto=trayecto_concepcion_talcahuano,
        terminado_en=t_dia2_tarde,
    )
    Viaje.objects.filter(pk=viaje_terminado_3.pk).update(
        creado_en=t_dia2_borde_ini
    )
    crear_reserva(
        viaje_terminado_3, pasajero_1, estado=ReservaViaje.Estado.CONFIRMADO
    )
    crear_evento_fijo(
        viaje_terminado_3,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia2_borde_ini,
        actor=conductor_concepcion,
    )
    crear_evento_fijo(
        viaje_terminado_3,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia2_borde_ini,
        actor=pasajero_1,
        afectado=pasajero_1,
    )
    crear_evento_fijo(
        viaje_terminado_3,
        RegistroEventoViaje.EVENTO_TERMINO,
        t_dia2_tarde,
        actor=conductor_concepcion,
    )

    # 4. Viaje terminado en sede Temuco (dia 1)
    viaje_terminado_temuco = Viaje.objects.create(
        conductor=conductor_temuco,
        origen='Temuco',
        destino='Padre Las Casas',
        hora='08:00',
        cupos=2,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_TERMINADO,
        trayecto=trayecto_temuco_padre_las_casas,
        terminado_en=t_dia1_manana,
    )
    Viaje.objects.filter(pk=viaje_terminado_temuco.pk).update(
        creado_en=t_dia1_manana
    )
    crear_reserva(
        viaje_terminado_temuco,
        pasajero_3,
        estado=ReservaViaje.Estado.CONFIRMADO,
    )
    crear_evento_fijo(
        viaje_terminado_temuco,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_manana,
        actor=conductor_temuco,
    )
    crear_evento_fijo(
        viaje_terminado_temuco,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_manana,
        actor=pasajero_3,
        afectado=pasajero_3,
    )
    crear_evento_fijo(
        viaje_terminado_temuco,
        RegistroEventoViaje.EVENTO_TERMINO,
        t_dia1_manana,
        actor=conductor_temuco,
    )

    # 5. Viaje activo SIN reservas (caso de borde, hora 08:30)
    viaje_activo_sin_reservas = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Talcahuano',
        hora='08:30',
        cupos=4,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_PROGRAMADO,
        trayecto=trayecto_concepcion_talcahuano,
    )
    Viaje.objects.filter(pk=viaje_activo_sin_reservas.pk).update(
        creado_en=t_dia1_manana
    )
    crear_evento_fijo(
        viaje_activo_sin_reservas,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_manana,
        actor=conductor_concepcion,
    )

    # 6. Viaje activo CON reservas (para rutas_mayor_demanda y horarios_punta)
    viaje_activo_con_demanda = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Coronel',
        hora='18:15',
        cupos=2,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_INICIADO,
        trayecto=trayecto_concepcion_coronel,
    )
    Viaje.objects.filter(pk=viaje_activo_con_demanda.pk).update(
        creado_en=t_dia1_borde_fin
    )
    crear_reserva(
        viaje_activo_con_demanda,
        pasajero_1,
        estado=ReservaViaje.Estado.RESERVADO,
    )
    crear_reserva(
        viaje_activo_con_demanda,
        pasajero_2,
        estado=ReservaViaje.Estado.RESERVADO,
    )
    crear_evento_fijo(
        viaje_activo_con_demanda,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_borde_fin,
        actor=conductor_concepcion,
    )
    crear_evento_fijo(
        viaje_activo_con_demanda,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_borde_fin,
        actor=pasajero_1,
        afectado=pasajero_1,
    )
    crear_evento_fijo(
        viaje_activo_con_demanda,
        RegistroEventoViaje.EVENTO_RESERVA,
        t_dia1_borde_fin,
        actor=pasajero_2,
        afectado=pasajero_2,
    )

    # 7. Viaje cancelado (no debe contar como completado aunque tenga reserva)
    viaje_cancelado = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Coronel',
        hora='10:00',
        cupos=3,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_CANCELADO,
        trayecto=trayecto_concepcion_coronel,
    )
    Viaje.objects.filter(pk=viaje_cancelado.pk).update(
        creado_en=t_dia1_manana
    )
    crear_reserva(
        viaje_cancelado, pasajero_2, estado=ReservaViaje.Estado.CANCELADO
    )
    crear_evento_fijo(
        viaje_cancelado,
        RegistroEventoViaje.EVENTO_CREACION,
        t_dia1_manana,
        actor=conductor_concepcion,
    )
    crear_evento_fijo(
        viaje_cancelado,
        RegistroEventoViaje.EVENTO_CANCELACION_VIAJE,
        t_dia1_manana,
        actor=conductor_concepcion,
    )

    # 8. Viaje no realizado (sin evento de termino)
    viaje_no_realizado = Viaje.objects.create(
        conductor=conductor_concepcion,
        origen='Concepcion',
        destino='Talcahuano',
        hora='12:00',
        cupos=2,
        fecha=FECHA_DIA_1,
        estado=Viaje.ESTADO_NO_REALIZADO,
        trayecto=trayecto_concepcion_talcahuano,
    )
    Viaje.objects.filter(pk=viaje_no_realizado.pk).update(
        creado_en=t_dia1_manana
    )

    # Evaluaciones hacia conductor_concepcion en los 3 viajes terminados
    # (cumple min_viajes=3 y min_evaluaciones=3 con promedio (5+4+5+5)/4=4.75)
    EvaluacionUsuario.objects.create(
        evaluador=pasajero_1,
        evaluado=conductor_concepcion,
        viaje=viaje_terminado_1,
        puntuacion=5,
    )
    EvaluacionUsuario.objects.create(
        evaluador=pasajero_2,
        evaluado=conductor_concepcion,
        viaje=viaje_terminado_1,
        puntuacion=4,
    )
    EvaluacionUsuario.objects.create(
        evaluador=pasajero_1,
        evaluado=conductor_concepcion,
        viaje=viaje_terminado_2,
        puntuacion=5,
    )
    EvaluacionUsuario.objects.create(
        evaluador=pasajero_1,
        evaluado=conductor_concepcion,
        viaje=viaje_terminado_3,
        puntuacion=5,
    )

    # Evaluaciones hacia pasajero_1 desde conductor_concepcion en los 3 viajes
    # terminados (cumple min_viajes=3 y min_evaluaciones=3, promedio 4.00)
    for viaje_term in (
        viaje_terminado_1,
        viaje_terminado_2,
        viaje_terminado_3,
    ):
        EvaluacionUsuario.objects.create(
            evaluador=conductor_concepcion,
            evaluado=pasajero_1,
            viaje=viaje_term,
            puntuacion=4,
        )

    # Evaluacion en viaje cancelado (NO debe entrar al ranking)
    EvaluacionUsuario.objects.create(
        evaluador=pasajero_2,
        evaluado=conductor_concepcion,
        viaje=viaje_cancelado,
        puntuacion=1,
    )

    # Recompensas para pruebas de elegibilidad
    recompensa_activa = Recompensa.objects.create(
        nombre='Descuento Combustible',
        socio_comercial='Copec',
        beneficio='15% descuento',
        vigente_desde=date(2026, 10, 1),
        vigente_hasta=date(2026, 10, 31),
        reputacion_minima=Decimal('4.50'),
        viajes_completados_minimos=3,
        evaluaciones_minimas=3,
        activa=True,
    )
    recompensa_inactiva = Recompensa.objects.create(
        nombre='Beneficio Inactivo',
        socio_comercial='Socio X',
        beneficio='Inactivo',
        vigente_desde=date(2026, 10, 1),
        vigente_hasta=date(2026, 10, 31),
        activa=False,
    )
    recompensa_futura = Recompensa.objects.create(
        nombre='Beneficio Futuro',
        socio_comercial='Socio Y',
        beneficio='Futuro',
        vigente_desde=date(2026, 11, 1),
        vigente_hasta=date(2026, 11, 30),
        activa=True,
    )
    recompensa_expirada = Recompensa.objects.create(
        nombre='Beneficio Expirado',
        socio_comercial='Socio Z',
        beneficio='Expirado',
        vigente_desde=date(2026, 9, 1),
        vigente_hasta=date(2026, 9, 30),
        activa=True,
    )

    return EscenarioPanelDeterminista(
        administrador=administrador,
        superadministrador=superadministrador,
        conductor_concepcion=conductor_concepcion,
        conductor_temuco=conductor_temuco,
        pasajero_1=pasajero_1,
        pasajero_2=pasajero_2,
        pasajero_3=pasajero_3,
        trayecto_concepcion_coronel=trayecto_concepcion_coronel,
        trayecto_concepcion_talcahuano=trayecto_concepcion_talcahuano,
        trayecto_temuco_padre_las_casas=trayecto_temuco_padre_las_casas,
        viaje_terminado_1=viaje_terminado_1,
        viaje_terminado_2=viaje_terminado_2,
        viaje_terminado_3=viaje_terminado_3,
        viaje_terminado_temuco=viaje_terminado_temuco,
        viaje_activo_sin_reservas=viaje_activo_sin_reservas,
        viaje_cancelado=viaje_cancelado,
        viaje_no_realizado=viaje_no_realizado,
        viaje_activo_con_demanda=viaje_activo_con_demanda,
        recompensa_activa=recompensa_activa,
        recompensa_inactiva=recompensa_inactiva,
        recompensa_futura=recompensa_futura,
        recompensa_expirada=recompensa_expirada,
    )
