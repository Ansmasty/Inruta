"""Pruebas unitarias para constantes, es_peticion_ajax y referencias (M4)."""
from __future__ import annotations

from django.test import RequestFactory, SimpleTestCase

from nucleo.http import es_peticion_ajax
from usuarios import constantes
from usuarios.constantes import (
    CARRERAS_INSTITUCIONALES,
    ESTACIONAMIENTOS_POR_SEDE,
    ESTACIONAMIENTO_POR_DEFECTO,
    MENSAJE_METODO_NO_PERMITIDO,
    MENSAJE_METODO_NO_PERMITIDO_PUNTO,
    MENSAJE_VIAJE_NO_EXISTE,
    PRIORIDAD_ALERTA_ALTA,
    PRIORIDAD_ALERTA_MEDIA,
    SEDES_INSTITUCIONALES,
)
from usuarios.referencias import crear_referencia_usuario


class PruebasUtilidadesDry(SimpleTestCase):
    """Verifica el catalogo de constantes, deteccion AJAX y referencias."""

    def setUp(self) -> None:
        """Inicializa la fabrica de peticiones HTTP."""
        self.fabrica = RequestFactory()

    def test_constantes_institucionales_y_estacionamientos(self) -> None:
        """Verifica sedes, carreras, estacionamientos y literales base."""
        self.assertEqual(
            CARRERAS_INSTITUCIONALES,
            [
                'Analista Programador',
                'Ingeniería en Informática',
                'Ingeniería en Ciberseguridad',
                'Ingeniería en Automatización',
                'Ingeniería en Administración',
            ],
        )
        self.assertEqual(
            SEDES_INSTITUCIONALES,
            [
                'San Pedro de la Paz',
                'Concepción-Talcahuano',
                'Chillán',
                'Los Ángeles',
                'Temuco',
            ],
        )
        self.assertEqual(
            set(ESTACIONAMIENTOS_POR_SEDE.keys()),
            set(SEDES_INSTITUCIONALES),
        )
        self.assertEqual(
            ESTACIONAMIENTOS_POR_SEDE['San Pedro de la Paz'],
            ['Estacionamiento Torre A', 'Estacionamiento Torre B'],
        )
        self.assertEqual(
            ESTACIONAMIENTOS_POR_SEDE['Concepción-Talcahuano'],
            [ESTACIONAMIENTO_POR_DEFECTO],
        )
        self.assertEqual(PRIORIDAD_ALERTA_MEDIA, 'media')
        self.assertEqual(PRIORIDAD_ALERTA_ALTA, 'alta')
        self.assertEqual(
            MENSAJE_VIAJE_NO_EXISTE, 'El viaje solicitado no existe.'
        )
        self.assertEqual(
            MENSAJE_METODO_NO_PERMITIDO_PUNTO, 'Método no permitido.'
        )
        self.assertEqual(MENSAJE_METODO_NO_PERMITIDO, 'Método no permitido')

    def test_constantes_no_incluye_es_peticion_ajax(self) -> None:
        """Verifica que constantes no defina ni exporte es_peticion_ajax."""
        self.assertFalse(hasattr(constantes, 'es_peticion_ajax'))

    def test_es_peticion_ajax_distingue_cabecera_exacta(self) -> None:
        """Verifica que es_peticion_ajax compruebe X-Requested-With."""
        peticion_normal = self.fabrica.get('/')
        self.assertFalse(es_peticion_ajax(peticion_normal))

        peticion_ajax = self.fabrica.get(
            '/', HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertTrue(es_peticion_ajax(peticion_ajax))

        peticion_otro_valor = self.fabrica.get(
            '/', HTTP_X_REQUESTED_WITH='Fetch'
        )
        self.assertFalse(es_peticion_ajax(peticion_otro_valor))

    def test_crear_referencia_usuario_determinista_y_manejo_de_none(
        self,
    ) -> None:
        """Verifica formato USR-<12 hex>, determinismo y retorno vacio."""
        self.assertEqual(crear_referencia_usuario(None), '')

        ref_1 = crear_referencia_usuario(42)
        ref_1_repetida = crear_referencia_usuario(42)
        ref_2 = crear_referencia_usuario(43)

        self.assertEqual(ref_1, ref_1_repetida)
        self.assertNotEqual(ref_1, ref_2)
        self.assertTrue(ref_1.startswith('USR-'))
        self.assertEqual(len(ref_1), 16)
