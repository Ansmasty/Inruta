from datetime import date, time, timedelta
import unittest

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone

from ..validators import (
    calcular_penalizacion_cancelacion,
    validar_cupos,
    validar_fecha_viaje,
    validar_hora_viaje,
    validar_nombre_completo,
    validar_rango_horario,
    validar_transicion_estado,
)


class PruebasValidadoresViajeYUsuario(SimpleTestCase):
    """Pruebas de caracterizacion para usuarios/validators.py."""

    def test_validar_transicion_estado_identica_es_permitida(self) -> None:
        """Cualquier transicion hacia el mismo estado retorna True."""
        estados = (
            'programado',
            'iniciado',
            'en_viaje',
            'terminado',
            'cancelado',
            'no_realizado',
        )
        for estado in estados:
            with self.subTest(estado=estado):
                self.assertTrue(validar_transicion_estado(estado, estado))

    def test_validar_transicion_estado_todas_las_permitidas(self) -> None:
        """Verifica las transiciones permitidas en la maquina de estados."""
        permitidas = (
            ('programado', 'iniciado'),
            ('programado', 'cancelado'),
            ('programado', 'no_realizado'),
            ('iniciado', 'en_viaje'),
            ('iniciado', 'cancelado'),
            ('en_viaje', 'terminado'),
            ('en_viaje', 'cancelado'),
        )
        for origen, destino in permitidas:
            with self.subTest(origen=origen, destino=destino):
                self.assertTrue(validar_transicion_estado(origen, destino))

    def test_validar_transicion_estado_todas_las_prohibidas(self) -> None:
        """Verifica que todas las transiciones no permitidas lancen error."""
        prohibidas = (
            ('programado', 'en_viaje'),
            ('programado', 'terminado'),
            ('iniciado', 'programado'),
            ('iniciado', 'terminado'),
            ('iniciado', 'no_realizado'),
            ('en_viaje', 'programado'),
            ('en_viaje', 'iniciado'),
            ('en_viaje', 'no_realizado'),
            ('terminado', 'programado'),
            ('terminado', 'iniciado'),
            ('terminado', 'en_viaje'),
            ('terminado', 'cancelado'),
            ('terminado', 'no_realizado'),
            ('cancelado', 'programado'),
            ('cancelado', 'iniciado'),
            ('cancelado', 'en_viaje'),
            ('cancelado', 'terminado'),
            ('cancelado', 'no_realizado'),
            ('no_realizado', 'programado'),
            ('no_realizado', 'iniciado'),
            ('no_realizado', 'en_viaje'),
            ('no_realizado', 'terminado'),
            ('no_realizado', 'cancelado'),
            ('desconocido', 'iniciado'),
        )
        for origen, destino in prohibidas:
            with self.subTest(origen=origen, destino=destino):
                with self.assertRaises(ValidationError) as ctx:
                    validar_transicion_estado(origen, destino)
                self.assertIn(
                    f'No se puede cambiar el estado de "{origen}" '
                    f'a "{destino}".',
                    ctx.exception.messages,
                )

    def test_calcular_penalizacion_cancelacion_por_estado(self) -> None:
        """Solo 'iniciado' y 'en_viaje' aplican penalizacion."""
        self.assertTrue(calcular_penalizacion_cancelacion('iniciado'))
        self.assertTrue(calcular_penalizacion_cancelacion('en_viaje'))
        for estado_sin_penalizacion in (
            'programado',
            'terminado',
            'cancelado',
            'no_realizado',
        ):
            with self.subTest(estado=estado_sin_penalizacion):
                self.assertFalse(
                    calcular_penalizacion_cancelacion(
                        estado_sin_penalizacion
                    )
                )

    def test_validar_fecha_viaje_hoy_futuro_y_none(self) -> None:
        """Acepta None, la fecha actual local y fechas futuras."""
        hoy: date = timezone.localdate()
        validar_fecha_viaje(None)
        validar_fecha_viaje(hoy)
        validar_fecha_viaje(hoy + timedelta(days=1))

    def test_validar_fecha_viaje_en_el_pasado_lanza_error(self) -> None:
        """Rechaza fechas anteriores a localdate con mensaje exacto."""
        ayer: date = timezone.localdate() - timedelta(days=1)
        with self.assertRaises(ValidationError) as ctx:
            validar_fecha_viaje(ayer)
        self.assertIn(
            'La fecha de viaje no puede ser en el pasado.',
            ctx.exception.messages,
        )

    def test_validar_cupos_limites_validos_e_invalidos(self) -> None:
        """Caracteriza validar_cupos (1..8); hoy sin uso directo en vistas."""
        # COMPORTAMIENTO ACTUAL (posible defecto): validar_cupos esta
        # definida en validators.py y asociada a Viaje.cupos, pero las vistas
        # RegistrarViaje y modificar_viaje no invocan full_clean() ni usan
        # esta funcion directamente.
        for cupo_valido in range(1, 9):
            with self.subTest(cupo=cupo_valido):
                validar_cupos(cupo_valido)

        for cupo_invalido in (-5, 0, 9, 100):
            with self.subTest(cupo=cupo_invalido):
                with self.assertRaises(ValidationError) as ctx:
                    validar_cupos(cupo_invalido)
                self.assertIn(
                    'El número de cupos debe estar entre 1 y 8.',
                    ctx.exception.messages,
                )

    def test_validar_rango_horario_casos_validos_e_invalidos(self) -> None:
        """Caracteriza validar_rango_horario; hoy sin uso en ninguna vista."""
        # COMPORTAMIENTO ACTUAL (posible defecto): validar_rango_horario no
        # se invoca en ninguna vista ni modelo del proyecto. Ademas, cuando
        # salida_hasta < salida_desde le suma 1 dia (+24h), por lo que nunca
        # entra en la rama 'diferencia < 0' y lanza el error de superar
        # max_diferencia_minutos.
        validar_rango_horario(None, time(8, 0))
        validar_rango_horario(time(6, 0), None)
        validar_rango_horario(time(6, 0), time(8, 0))
        validar_rango_horario(time(8, 0), time(9, 30), 90)

        with self.assertRaises(ValidationError) as ctx_temprano:
            validar_rango_horario(time(5, 59), time(7, 0))
        self.assertIn(
            'Los viajes no pueden programarse antes de las 06:00.',
            ctx_temprano.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_exceso:
            validar_rango_horario(time(8, 0), time(10, 1))
        self.assertIn(
            'El rango de flexibilidad de salida no puede superar los '
            '120 minutos.',
            ctx_exceso.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_invertido:
            validar_rango_horario(time(10, 0), time(9, 0))
        self.assertIn(
            'El rango de flexibilidad de salida no puede superar los '
            '120 minutos.',
            ctx_invertido.exception.messages,
        )

    def test_validar_nombre_completo_casos_borde_y_tipos(self) -> None:
        """Verifica tipo no string, longitud exacta 100 y caracteres."""
        validar_nombre_completo('A' * 100)
        validar_nombre_completo("Juan-Pablo D'Arcy Jr.")

        with self.assertRaises(ValidationError) as ctx_tipo:
            validar_nombre_completo(12345)  # type: ignore[arg-type]
        self.assertIn(
            'El nombre completo debe ser una cadena de texto.',
            ctx_tipo.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_vacio:
            validar_nombre_completo('   ')
        self.assertIn(
            'El nombre completo no puede estar vacío.',
            ctx_vacio.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_largo:
            validar_nombre_completo('B' * 101)
        self.assertIn(
            'El nombre completo no puede superar los 100 caracteres.',
            ctx_largo.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_chars:
            validar_nombre_completo('Nombre_Con_Guion_Bajo')
        self.assertIn(
            'El nombre completo contiene caracteres no permitidos.',
            ctx_chars.exception.messages,
        )

    def test_validar_hora_viaje_casos_validos_e_invalidos(self) -> None:
        """Verifica que validar_hora_viaje acepte HH:MM y HH:MM:SS (C5)."""
        # Casos validos
        self.assertEqual(validar_hora_viaje('08:30'), time(8, 30))
        self.assertEqual(validar_hora_viaje('08:30:45'), time(8, 30, 45))
        self.assertEqual(validar_hora_viaje('00:00'), time(0, 0))
        self.assertEqual(validar_hora_viaje('23:59:59'), time(23, 59, 59))
        self.assertEqual(validar_hora_viaje('  14:15  '), time(14, 15))

        # Casos invalidos
        casos_invalidos = (
            None,
            '',
            '   ',
            123,  # type: ignore[arg-type]
            '25:00',
            '12:60',
            'hora_invalida',
            '8:3',
        )
        for caso in casos_invalidos:
            with self.subTest(caso=caso):
                with self.assertRaises(ValidationError) as ctx:
                    validar_hora_viaje(caso)
                self.assertIn(
                    'La hora del viaje no es válida.',
                    ctx.exception.messages,
                )


if __name__ == '__main__':
    unittest.main()
