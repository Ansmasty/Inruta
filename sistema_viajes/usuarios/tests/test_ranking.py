"""Pruebas de caracterizacion para usuarios/ranking.py (3.1)."""
from decimal import Decimal
from unittest.mock import patch

from django.core import signing
from django.test import TestCase

from .. import ranking
from ..models import RegistroEventoViaje
from ..referencias import crear_referencia_usuario
from .datos_panel import (
    FECHA_DIA_1,
    MOMENTO_FIJO_SANTIAGO,
    construir_escenario_panel,
    crear_evento_fijo,
)


class PruebasCaracterizacionRanking(TestCase):
    """Congela el orden, puntajes y elegibilidad de ranking.py."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Puebla el escenario determinista una sola vez."""
        cls.escenario = construir_escenario_panel()

    def test_obtener_ranking_orden_puntajes_y_referencias(self) -> None:
        """Verifica orden, reputacion, conteos y referencia anonimizada."""
        # COMPORTAMIENTO ACTUAL (posible defecto): construir_consulta_ranking
        # reconstruye "viaje terminado" uniendo eventos_trazabilidad con
        # filter(tipo_evento='termino') y exclude(tipo_evento__in=[
        # 'cancelacion_viaje', 'cancelacion_reserva']).
        # CARACTERIZACION: se optimizará en M6
        resultado = ranking.obtener_ranking()
        self.assertEqual(len(resultado), 2)

        primero = resultado[0]
        self.assertEqual(primero['posicion'], 1)
        self.assertEqual(
            primero['usuario_ref'],
            crear_referencia_usuario(
                self.escenario.conductor_concepcion.id
            ),
        )
        self.assertTrue(primero['usuario_ref'].startswith('USR-'))
        self.assertEqual(len(primero['usuario_ref']), 16)
        self.assertEqual(
            signing.loads(
                primero['usuario_token'], salt='inruta-ranking-user'
            ),
            self.escenario.conductor_concepcion.id,
        )
        self.assertAlmostEqual(
            float(primero['reputacion']), float(Decimal('4.75')), places=2
        )
        self.assertEqual(primero['viajes_completados'], 3)
        self.assertEqual(primero['evaluaciones_validas'], 4)

        segundo = resultado[1]
        self.assertEqual(segundo['posicion'], 2)
        self.assertEqual(
            segundo['usuario_ref'],
            crear_referencia_usuario(self.escenario.pasajero_1.id),
        )
        self.assertAlmostEqual(
            float(segundo['reputacion']), float(Decimal('4.00')), places=2
        )
        self.assertEqual(segundo['viajes_completados'], 3)
        self.assertEqual(segundo['evaluaciones_validas'], 3)

    def test_obtener_ranking_filtro_por_sede_y_validaciones(self) -> None:
        """Verifica filtro por sede y errores por parametros invalidos."""
        en_conce = ranking.obtener_ranking(sede='Concepción-Talcahuano')
        self.assertEqual(len(en_conce), 2)

        en_temuco = ranking.obtener_ranking(sede='Temuco')
        self.assertEqual(en_temuco, [])

        for limite_invalido in (0, 101):
            with self.subTest(limit=limite_invalido):
                with self.assertRaises(ValueError) as ctx_lim:
                    ranking.obtener_ranking(limit=limite_invalido)
                self.assertEqual(
                    str(ctx_lim.exception),
                    'El limite debe estar entre 1 y 100.',
                )

        with self.assertRaises(ValueError) as ctx_umb:
            ranking.obtener_ranking(min_viajes=0)
        self.assertEqual(
            str(ctx_umb.exception), 'Los umbrales deben ser positivos.'
        )

    def test_exclusion_de_viaje_por_cancelacion_de_reserva_ajena(
        self,
    ) -> None:
        """Documenta que cancelacion_reserva excluye todo el viaje."""
        # COMPORTAMIENTO ACTUAL (posible defecto): construir_consulta_ranking
        # excluye viajes que tengan CUALQUIER evento 'cancelacion_reserva',
        # aunque el viaje se haya terminado con otros pasajeros. Al registrar
        # una cancelacion de reserva en viaje_terminado_3, los participantes
        # bajan de 3 a 2 viajes_completados y desaparecen del ranking.
        # CARACTERIZACION: se optimizará en M6
        crear_evento_fijo(
            self.escenario.viaje_terminado_3,
            RegistroEventoViaje.EVENTO_CANCELACION_RESERVA,
            MOMENTO_FIJO_SANTIAGO,
            actor=self.escenario.pasajero_2,
            afectado=self.escenario.pasajero_2,
        )
        self.assertEqual(ranking.obtener_ranking(), [])

    def test_obtener_usuarios_elegibles_recompensa_vigencia_y_umbrales(
        self,
    ) -> None:
        """Verifica elegibilidad con fecha fija (mock timezone.localdate)."""
        with patch.object(
            ranking.timezone, 'localdate', return_value=FECHA_DIA_1
        ):
            # Recompensa activa exige reputacion >= 4.50 -> conductor (4.75)
            elegibles = ranking.obtener_usuarios_elegibles_recompensa(
                self.escenario.recompensa_activa
            )
            self.assertEqual(len(elegibles), 1)
            self.assertEqual(
                elegibles[0]['evaluado_id'],
                self.escenario.conductor_concepcion.id,
            )

            # Recompensas inactiva, futura y expirada devuelven []
            self.assertEqual(
                ranking.obtener_usuarios_elegibles_recompensa(
                    self.escenario.recompensa_inactiva
                ),
                [],
            )
            self.assertEqual(
                ranking.obtener_usuarios_elegibles_recompensa(
                    self.escenario.recompensa_futura
                ),
                [],
            )
            self.assertEqual(
                ranking.obtener_usuarios_elegibles_recompensa(
                    self.escenario.recompensa_expirada
                ),
                [],
            )
