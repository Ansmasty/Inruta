"""Pruebas de caracterizacion para impacto_institucional.py (3.1)."""
from decimal import Decimal

from django.test import TestCase

from ..impacto_institucional import ServicioImpactoInstitucional
from ..models import (
    RegistroEventoViaje,
    ReservaViaje,
    TrayectoGeografico,
    Viaje,
)
from ..services import FiltrosDashboard
from .datos_panel import (
    FECHA_DIA_1,
    FECHA_DIA_2,
    MOMENTO_FIJO_SANTIAGO,
    construir_escenario_panel,
    crear_evento_fijo,
)
from .utilidades import crear_conductor, crear_reserva, crear_usuario


class PruebasCaracterizacionImpactoInstitucional(TestCase):
    """Congela los indicadores ambientales, economicos y territoriales."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Puebla el escenario determinista una sola vez."""
        cls.escenario = construir_escenario_panel()

    def test_impacto_ambiental_y_coincidencia_vehiculos_pasajeros(
        self,
    ) -> None:
        """Verifica CO2 y que vehiculos_evitados == pasajeros_movilizados."""
        # Regla de negocio: cada pasajero movilizado representa un vehiculo
        # evitado en la via (D4).
        # Calculo exacto de CO2 sobre las 5 reservas de viajes terminados:
        # - viaje_terminado_1 (2 reservas): 2 * (25.00 * 0.2000) = 10.000
        # - viaje_terminado_2 (1 reserva):  1 * (25.00 * 0.2000) =  5.000
        # - viaje_terminado_3 (1 reserva):  1 * (15.00 * 0.1500) =  2.250
        # - viaje_terminado_temuco (1 res): 1 * (10.00 * 0.1800) =  1.800
        # Total CO2 = 19.050 kg; pasajeros distintos = 3 (pas1, pas2, pas3).
        ambiental = ServicioImpactoInstitucional.obtener_impacto_ambiental()
        self.assertEqual(ambiental['co2_kg'], Decimal('19.050'))
        self.assertEqual(ambiental['vehiculos_evitados'], 3)
        self.assertEqual(ambiental['pasajeros_movilizados'], 3)
        self.assertEqual(
            ambiental['vehiculos_evitados'],
            ambiental['pasajeros_movilizados'],
        )

        # Filtrando por sede Concepcion-Talcahuano:
        # CO2 = 10.000 + 5.000 + 2.250 = 17.250; pasajeros distintos = 2
        filtros_conce = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_2,
            sede='Concepción-Talcahuano',
        )
        ambiental_conce = (
            ServicioImpactoInstitucional.obtener_impacto_ambiental(
                filtros_conce
            )
        )
        self.assertEqual(ambiental_conce['co2_kg'], Decimal('17.250'))
        self.assertEqual(ambiental_conce['vehiculos_evitados'], 2)
        self.assertEqual(ambiental_conce['pasajeros_movilizados'], 2)

    def test_ahorro_economico_exacto(self) -> None:
        """Verifica ahorro_combustible y viajes_con_ahorro."""
        # Calculo exacto de ahorro de combustible:
        # - viaje_terminado_1 (2 reservas): 2 * (25.00 * 100) = 5000.00
        # - viaje_terminado_2 (1 reserva):  1 * (25.00 * 100) = 2500.00
        # - viaje_terminado_3 (1 reserva):  1 * (15.00 * 80)  = 1200.00
        # - viaje_terminado_temuco (1 res): 1 * (10.00 * 90)  =  900.00
        # Total = 9600.00; viajes unicos completados con ahorro = 4 (D3).
        economico = ServicioImpactoInstitucional.obtener_ahorro_economico()
        self.assertEqual(
            economico['ahorro_combustible'], Decimal('9600.00')
        )
        self.assertEqual(economico['viajes_con_ahorro'], 4)

    def test_top_comunas_y_join_independiente_de_fechas(self) -> None:
        """Verifica top comunas con filtrado directo en terminado_en (D1)."""
        comunas_origen = list(
            ServicioImpactoInstitucional.obtener_top_comunas(origen=True)
        )
        self.assertEqual(
            comunas_origen,
            [
                {
                    'trayecto__comuna_origen': 'Concepcion',
                    'viajes': 3,
                    'pasajeros': 2,
                },
                {
                    'trayecto__comuna_origen': 'Temuco',
                    'viajes': 1,
                    'pasajeros': 1,
                },
            ],
        )

        comunas_destino = list(
            ServicioImpactoInstitucional.obtener_top_comunas(origen=False)
        )
        self.assertEqual(
            comunas_destino,
            [
                {
                    'trayecto__comuna_destino': 'Coronel',
                    'viajes': 2,
                    'pasajeros': 2,
                },
                {
                    'trayecto__comuna_destino': 'Padre Las Casas',
                    'viajes': 1,
                    'pasajeros': 1,
                },
                {
                    'trayecto__comuna_destino': 'Talcahuano',
                    'viajes': 1,
                    'pasajeros': 1,
                },
            ],
        )

        # Con filtrado por terminado_en (D1), viaje_terminado_2 (dia 2)
        # no aparece al filtrar solo por dia 1. Solo figura viaje_terminado_1.
        filtros_dia_1_conce = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_1,
            sede='Concepción-Talcahuano',
        )
        comunas_dia_1 = list(
            ServicioImpactoInstitucional.obtener_top_comunas(
                origen=False, filtros=filtros_dia_1_conce
            )
        )
        self.assertEqual(
            comunas_dia_1,
            [
                {
                    'trayecto__comuna_destino': 'Coronel',
                    'viajes': 1,
                    'pasajeros': 2,
                }
            ],
        )

        filtros_dia_2_conce = FiltrosDashboard(
            fecha_desde=FECHA_DIA_2,
            fecha_hasta=FECHA_DIA_2,
            sede='Concepción-Talcahuano',
        )
        comunas_dia_2 = list(
            ServicioImpactoInstitucional.obtener_top_comunas(
                origen=False, filtros=filtros_dia_2_conce
            )
        )
        self.assertEqual(
            comunas_dia_2,
            [
                {
                    'trayecto__comuna_destino': 'Coronel',
                    'viajes': 1,
                    'pasajeros': 1,
                },
                {
                    'trayecto__comuna_destino': 'Talcahuano',
                    'viajes': 1,
                    'pasajeros': 1,
                },
            ],
        )

    def test_rutas_mayor_demanda_y_horarios_punta_e_indicadores(
        self,
    ) -> None:
        """Verifica rutas_mayor_demanda, horarios_punta e indicadores."""
        filtros = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_2,
            sede='Concepción-Talcahuano',
        )
        rutas = list(
            ServicioImpactoInstitucional.obtener_rutas_mayor_demanda(filtros)
        )
        # Solo cuenta reservas de viajes activos (viaje_activo_con_demanda)
        self.assertEqual(
            rutas,
            [
                {
                    'viaje__trayecto__comuna_origen': 'Concepcion',
                    'viaje__trayecto__comuna_destino': 'Coronel',
                    'reservas': 2,
                    'usuarios': 2,
                }
            ],
        )

        horarios = list(
            ServicioImpactoInstitucional.obtener_horarios_punta(filtros)
        )
        # Viajes activos en Concepcion: viaje_activo_sin_reservas (08:30,
        # 0 pasajeros) y viaje_activo_con_demanda (18:15, 2 pasajeros)
        self.assertEqual(
            horarios,
            [
                {'hora_punta': 8, 'viajes': 1, 'pasajeros': 0},
                {'hora_punta': 18, 'viajes': 1, 'pasajeros': 2},
            ],
        )

        paquete = ServicioImpactoInstitucional.obtener_indicadores(filtros)
        self.assertEqual(
            set(paquete.keys()),
            {
                'ambiental',
                'economico',
                'comunas_origen',
                'comunas_destino',
                'rutas_demanda',
                'horarios_punta',
            },
        )

    def test_top_comunas_y_horarios_punta_excluyen_reservas_no_confirmadas(
        self,
    ) -> None:
        """Verifica que solo la reserva confirmada cuente en comunas y hora."""
        conductor = crear_conductor(
            username='cond_a5_impacto',
            sede='Chillán',
        )
        pas_pendiente = crear_usuario('pas_pend_imp_a5', sede='Chillán')
        pas_cancelado = crear_usuario('pas_canc_imp_a5', sede='Chillán')
        pas_rechazado = crear_usuario('pas_rech_imp_a5', sede='Chillán')
        pas_confirmado = crear_usuario('pas_conf_imp_a5', sede='Chillán')

        trayecto_chillan = TrayectoGeografico.objects.create(
            comuna_origen='Chillan',
            comuna_destino='San Carlos',
            distancia_km=Decimal('20.00'),
            costo_combustible_km=Decimal('90.0000'),
            factor_co2_kg_km=Decimal('0.1800'),
        )

        # Viaje terminado con 4 reservas (pendiente, cancelada, rechazada,
        # confirmada) para probar obtener_top_comunas
        viaje_term = Viaje.objects.create(
            conductor=conductor,
            origen='Chillan',
            destino='San Carlos',
            hora='07:30',
            cupos=2,
            fecha=FECHA_DIA_1,
            estado=Viaje.ESTADO_TERMINADO,
            trayecto=trayecto_chillan,
            terminado_en=MOMENTO_FIJO_SANTIAGO,
        )
        crear_evento_fijo(
            viaje_term,
            RegistroEventoViaje.EVENTO_TERMINO,
            MOMENTO_FIJO_SANTIAGO,
            actor=conductor,
        )
        for pasajero, estado in (
            (pas_pendiente, ReservaViaje.Estado.PENDIENTE),
            (pas_cancelado, ReservaViaje.Estado.CANCELADO),
            (pas_rechazado, ReservaViaje.Estado.RECHAZADO),
            (pas_confirmado, ReservaViaje.Estado.CONFIRMADO),
        ):
            crear_reserva(viaje_term, pasajero, estado=estado)

        # Viaje activo con las mismas 4 reservas para probar horarios_punta
        viaje_activo = Viaje.objects.create(
            conductor=conductor,
            origen='Chillan',
            destino='San Carlos',
            hora='14:15',
            cupos=2,
            fecha=FECHA_DIA_1,
            estado=Viaje.ESTADO_INICIADO,
            trayecto=trayecto_chillan,
        )
        Viaje.objects.filter(pk=viaje_activo.pk).update(
            creado_en=MOMENTO_FIJO_SANTIAGO
        )
        for pasajero, estado in (
            (pas_pendiente, ReservaViaje.Estado.PENDIENTE),
            (pas_cancelado, ReservaViaje.Estado.CANCELADO),
            (pas_rechazado, ReservaViaje.Estado.RECHAZADO),
            (pas_confirmado, ReservaViaje.Estado.RESERVADO),
        ):
            crear_reserva(viaje_activo, pasajero, estado=estado)

        filtros_chillan = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_2,
            sede='Chillán',
        )
        comunas = list(
            ServicioImpactoInstitucional.obtener_top_comunas(
                origen=True, filtros=filtros_chillan
            )
        )
        self.assertEqual(
            comunas,
            [
                {
                    'trayecto__comuna_origen': 'Chillan',
                    'viajes': 1,
                    'pasajeros': 1,
                }
            ],
        )

        horarios = list(
            ServicioImpactoInstitucional.obtener_horarios_punta(
                filtros_chillan
            )
        )
        self.assertEqual(
            horarios,
            [{'hora_punta': 14, 'viajes': 1, 'pasajeros': 1}],
        )
