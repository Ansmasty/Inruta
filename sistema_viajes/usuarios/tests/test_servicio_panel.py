"""Pruebas de caracterizacion para usuarios/services.py (3.1)."""
from decimal import Decimal
import unittest

from django.db import connection
from django.test import TestCase

from ..models import RegistroEventoViaje, ReservaViaje, Viaje
from ..services import FiltrosDashboard, ServicioDashboard
from .datos_panel import (
    FECHA_DIA_1,
    FECHA_DIA_2,
    MOMENTO_FIJO_SANTIAGO,
    construir_escenario_panel,
    crear_evento_fijo,
)
from .utilidades import crear_conductor, crear_reserva, crear_usuario


class PruebasCaracterizacionServicioPanel(TestCase):
    """Congela resumen, ocupacion, calidad, serie temporal y filtros."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Puebla el escenario determinista una sola vez."""
        cls.escenario = construir_escenario_panel()

    def test_metricas_globales_resumen_ocupacion_calidad_y_serie(
        self,
    ) -> None:
        """Fija los valores exactos de obtener_metricas sobre el escenario."""
        # CARACTERIZACION: se optimizará en M6
        # CORREGIDO en cierre de A5: _ocupacion ahora filtra por
        # reservas_detalle__estado__in=ESTADOS_RESERVA_CONFIRMADOS,
        # excluyendo reservas pendientes, canceladas y rechazadas.
        metricas = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(
                fecha_desde=FECHA_DIA_1,
                fecha_hasta=FECHA_DIA_2,
            )
        )
        resumen = metricas['resumen']
        self.assertEqual(resumen['viajes_publicados'], 7)
        self.assertEqual(resumen['reservas'], 7)
        self.assertEqual(resumen['cancelaciones'], 1)
        self.assertEqual(resumen['finalizaciones'], 4)
        self.assertEqual(resumen['usuarios_activos'], 5)

        ocupacion = resumen['ocupacion']
        # 3 pasajeros distintos (pas1, pas2, pas3); suma de cupos de los 7
        # viajes con eventos en el periodo = 2+3+1+2+4+2+3 = 17; capacidad = 20
        self.assertEqual(ocupacion['pasajeros'], 3)
        self.assertEqual(ocupacion['cupos_disponibles'], 17)
        self.assertEqual(ocupacion['capacidad_inferida'], 20)
        self.assertEqual(ocupacion['porcentaje'], Decimal('15'))

        calidad = resumen['calidad']
        self.assertAlmostEqual(
            float(calidad['tasa_finalizacion']),
            float(Decimal(4) / Decimal(7) * 100),
            places=4,
        )
        self.assertAlmostEqual(
            float(calidad['tasa_cancelacion']),
            float(Decimal(1) / Decimal(7) * 100),
            places=4,
        )
        self.assertEqual(
            calidad['promedio_retraso_minutos'],
            Decimal('0'),
        )

        # Serie temporal por dia en America/Santiago:
        # Dia 1 (2026-10-05):
        # - publicados: 6 (vt1, vt2, vt_temuco, v_sin_res, v_demanda, v_canc)
        # - reservas: 6 (2 en vt1, 1 en vt2, 1 en vt_temuco, 2 en v_demanda)
        # - cancelaciones: 1 (en v_canc)
        # - finalizaciones: 2 (vt1 a las 23:59 y vt_temuco a las 08:00)
        # Dia 2 (2026-10-06):
        # - publicados: 1 (vt3 a las 00:00)
        # - reservas: 1 (vt3 a las 00:00)
        # - cancelaciones: 0
        # - finalizaciones: 2 (vt2 a las 00:00 y vt3 a las 18:30)
        self.assertEqual(
            metricas['serie_temporal'],
            [
                {
                    'fecha_periodo': FECHA_DIA_1,
                    'viajes_publicados': 6,
                    'reservas': 6,
                    'cancelaciones': 1,
                    'finalizaciones': 2,
                },
                {
                    'fecha_periodo': FECHA_DIA_2,
                    'viajes_publicados': 1,
                    'reservas': 1,
                    'cancelaciones': 0,
                    'finalizaciones': 2,
                },
            ],
        )

    @unittest.skipUnless(
        connection.vendor == 'mysql',
        'El fallo de json.loads sobre float ocurre en el conector MySQL.',
    )
    def test_evento_retraso_con_jsonfield_lanza_typeerror_en_mysql(
        self,
    ) -> None:
        """Caracteriza TypeError en _calidad al promediar JSONField."""
        # COMPORTAMIENTO ACTUAL (posible defecto): ServicioDashboard._calidad
        # ejecuta Avg('detalles__minutos_retraso') sin FloatField()
        # ni Cast. Cuando existe al menos un evento EVENTO_RETRASO en MySQL,
        # el driver retorna un float y el convertidor de JSONField invoca
        # json.loads(float), lanzando TypeError.
        # CARACTERIZACION: se optimizará en M6
        crear_evento_fijo(
            self.escenario.viaje_terminado_3,
            RegistroEventoViaje.EVENTO_RETRASO,
            MOMENTO_FIJO_SANTIAGO,
            actor=self.escenario.conductor_concepcion,
            detalles={'minutos_retraso': 12},
        )
        with self.assertRaises(TypeError):
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(
                    fecha_desde=FECHA_DIA_1,
                    fecha_hasta=FECHA_DIA_2,
                )
            )

    def test_filtros_por_sede_rol_y_estado_viaje(self) -> None:
        """Verifica las ramas de filtrado por sede, rol y estado_viaje."""
        por_temuco = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(sede='Temuco')
        )['resumen']
        self.assertEqual(por_temuco['viajes_publicados'], 1)
        self.assertEqual(por_temuco['finalizaciones'], 1)
        self.assertEqual(por_temuco['usuarios_activos'], 2)

        por_conductor = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(rol='conductor', estado_viaje='activo')
        )['resumen']
        self.assertEqual(por_conductor['viajes_publicados'], 2)
        self.assertEqual(por_conductor['reservas'], 2)

        por_pasajero = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(rol='pasajero', estado_viaje='inactivo')
        )['resumen']
        self.assertEqual(por_pasajero['reservas'], 5)

    def test_validacion_de_filtros_errores_exactos(self) -> None:
        """Cubre todas las excepciones de _validar_filtros."""
        with self.assertRaises(ValueError) as ctx_rol:
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(rol='administrador')
            )
        self.assertEqual(
            str(ctx_rol.exception),
            'El rol debe ser conductor o pasajero.',
        )

        with self.assertRaises(ValueError) as ctx_estado:
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(estado_viaje='pendiente')
            )
        self.assertEqual(
            str(ctx_estado.exception),
            'El estado del viaje debe ser activo o inactivo.',
        )

        with self.assertRaises(ValueError) as ctx_fechas:
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(
                    fecha_desde=FECHA_DIA_2,
                    fecha_hasta=FECHA_DIA_1,
                )
            )
        self.assertEqual(
            str(ctx_fechas.exception),
            'fecha_desde no puede ser posterior a fecha_hasta.',
        )

        with self.assertRaises(NotImplementedError) as ctx_inst:
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(institucion='INACAP')
            )
        self.assertEqual(
            str(ctx_inst.exception),
            'El filtro por institucion requiere un campo institucion '
            'en Usuario.',
        )

        with self.assertRaises(ValueError) as ctx_tz:
            ServicioDashboard.obtener_metricas(
                FiltrosDashboard(zona_horaria='Zona/Inexistente')
            )
        self.assertEqual(
            str(ctx_tz.exception),
            'La zona horaria no es valida.',
        )

    def test_ocupacion_y_filtro_pasajero_excluyen_reservas_no_confirmadas(
        self,
    ) -> None:
        """Verifica que pendiente, cancelada y rechazada no cuenten."""
        conductor = crear_conductor(
            username='cond_a5_panel',
            sede='Chillán',
        )
        pas_pendiente = crear_usuario('pas_pendiente_a5', sede='Chillán')
        pas_cancelado = crear_usuario('pas_cancelado_a5', sede='Chillán')
        pas_rechazado = crear_usuario('pas_rechazado_a5', sede='Chillán')
        pas_confirmado = crear_usuario('pas_confirmado_a5', sede='Chillán')

        viaje_mixto = Viaje.objects.create(
            conductor=conductor,
            origen='Chillan',
            destino='San Carlos',
            hora='10:00',
            cupos=3,
            fecha=FECHA_DIA_1,
            estado=Viaje.ESTADO_INICIADO,
        )
        crear_reserva(
            viaje_mixto, pas_pendiente, estado=ReservaViaje.Estado.PENDIENTE
        )
        crear_reserva(
            viaje_mixto, pas_cancelado, estado=ReservaViaje.Estado.CANCELADO
        )
        crear_reserva(
            viaje_mixto, pas_rechazado, estado=ReservaViaje.Estado.RECHAZADO
        )
        crear_reserva(
            viaje_mixto, pas_confirmado, estado=ReservaViaje.Estado.CONFIRMADO
        )

        viaje_solo_no_confirmadas = Viaje.objects.create(
            conductor=conductor,
            origen='Chillan',
            destino='Bulnes',
            hora='11:00',
            cupos=2,
            fecha=FECHA_DIA_1,
            estado=Viaje.ESTADO_PROGRAMADO,
        )
        crear_reserva(
            viaje_solo_no_confirmadas,
            pas_pendiente,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        crear_reserva(
            viaje_solo_no_confirmadas,
            pas_cancelado,
            estado=ReservaViaje.Estado.CANCELADO,
        )
        crear_reserva(
            viaje_solo_no_confirmadas,
            pas_rechazado,
            estado=ReservaViaje.Estado.RECHAZADO,
        )

        filtros_chillan = FiltrosDashboard(sede='Chillán', rol='pasajero')
        viajes_filtrados = list(
            ServicioDashboard._viajes_filtrados(filtros_chillan)
        )
        self.assertEqual(viajes_filtrados, [viaje_mixto])

        ocupacion = ServicioDashboard._ocupacion(
            Viaje.objects.filter(id=viaje_mixto.id).values('id')
        )
        self.assertEqual(ocupacion['pasajeros'], 1)
        self.assertEqual(ocupacion['cupos_disponibles'], 3)
        self.assertEqual(ocupacion['capacidad_inferida'], 4)
        self.assertEqual(ocupacion['porcentaje'], Decimal('25'))
