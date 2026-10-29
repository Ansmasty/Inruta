"""Pruebas de caracterizacion para impacto_institucional.py (3.1)."""
from decimal import Decimal

from django.test import TestCase

from ..impacto_institucional import ServicioImpactoInstitucional
from ..services import FiltrosDashboard
from .datos_panel import (
    FECHA_DIA_1,
    FECHA_DIA_2,
    construir_escenario_panel,
)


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
        # COMPORTAMIENTO ACTUAL (posible defecto): en obtener_impacto_ambiental
        # (impacto_institucional.py l.81-82), vehiculos_evitados y
        # pasajeros_movilizados usan exactamente la misma expresion
        # Count('usuario_afectado', distinct=True), por lo que siempre
        # coinciden.
        # CARACTERIZACION: se optimizará en M6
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
        # Total = 9600.00; eventos de reserva contados = 5.
        # COMPORTAMIENTO ACTUAL (posible defecto): la clave se llama
        # 'viajes_con_ahorro' pero cuenta filas de eventos de reserva
        # (Count('id', distinct=True) sobre RegistroEventoViaje), dando 5
        # en lugar de los 4 viajes terminados.
        # CARACTERIZACION: se optimizará en M6
        economico = ServicioImpactoInstitucional.obtener_ahorro_economico()
        self.assertEqual(
            economico['ahorro_combustible'], Decimal('9600.00')
        )
        self.assertEqual(economico['viajes_con_ahorro'], 5)

    def test_top_comunas_y_join_independiente_de_fechas(self) -> None:
        """Caracteriza top comunas y join independiente en completados."""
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

        # COMPORTAMIENTO ACTUAL (posible defecto): _viajes_completados filtra
        # por tipo_evento='termino' y luego llama a filtrar_por_fecha(...,
        # 'eventos_trazabilidad__ocurrido_en'), lo que en Django ORM genera
        # un segundo INNER JOIN independiente sobre eventos_trazabilidad.
        # Por eso, viaje_terminado_2 (creado el 05-oct a las 23:59 pero
        # terminado el 06-oct a las 00:00) aparece al filtrar solo por el
        # dia 05-oct (coincide con su evento de creacion).
        # CARACTERIZACION: se optimizará en M6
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
                    'viajes': 2,
                    'pasajeros': 2,
                }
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