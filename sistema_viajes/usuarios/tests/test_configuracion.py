"""Pruebas de configuracion Twelve-Factor y registro de eventos (M2)."""
from __future__ import annotations

import ast
import logging
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from usuarios import servicios_viaje
from usuarios.tests.utilidades import (
    CLAVE_PRUEBA_POR_DEFECTO,
    crear_usuario,
)


class PruebasConfiguracionLogging(TestCase):
    """Verifica el cumplimiento de Twelve-Factor XI (Logs) en InRuta."""

    def test_handler_consola_apunta_a_stdout_y_usuarios_lo_utiliza(
        self,
    ) -> None:
        """Verifica que LOGGING envie eventos de usuarios a sys.stdout."""
        config_logging = settings.LOGGING
        self.assertIn('handlers', config_logging)
        self.assertIn('consola', config_logging['handlers'])

        handler_consola = config_logging['handlers']['consola']
        self.assertEqual(
            handler_consola.get('class'),
            'logging.StreamHandler',
        )
        self.assertEqual(
            handler_consola.get('stream'),
            'ext://sys.stdout',
        )
        self.assertEqual(
            handler_consola.get('formatter'),
            'detallado',
        )

        logger_usuarios = config_logging['loggers'].get('usuarios', {})
        self.assertIn('consola', logger_usuarios.get('handlers', []))

    def test_registrador_info_en_servicio_emite_registro_capturable(
        self,
    ) -> None:
        """Verifica que registrador.info en servicios_viaje sea capturable."""
        usuario = crear_usuario('usuario_log_servicio')

        with self.assertLogs(
            'usuarios.servicios_viaje', level='INFO'
        ) as registros:
            servicios_viaje.enviar_alerta_focalizada(
                usuario=usuario,
                titulo='Alerta de prueba',
                mensaje='Primera alerta',
                tipo='sistema',
            )
            servicios_viaje.enviar_alerta_focalizada(
                usuario=usuario,
                titulo='Alerta de prueba',
                mensaje='Segunda alerta duplicada',
                tipo='sistema',
            )

        salida_unida = '\n'.join(registros.output)
        self.assertIn('Alerta duplicada omitida para usuario', salida_unida)
        self.assertIsInstance(
            servicios_viaje.registrador,
            logging.Logger,
        )

    def test_archivos_produccion_no_contienen_llamadas_a_print(self) -> None:
        """Falla si algun archivo .py de produccion invoca print()."""
        raiz_django = Path(settings.BASE_DIR)
        archivos_con_print: list[str] = []

        for ruta_py in sorted(raiz_django.rglob('*.py')):
            partes = set(ruta_py.parts)
            if (
                'tests' in partes
                or 'migrations' in partes
                or '__pycache__' in partes
            ):
                continue

            codigo = ruta_py.read_text(encoding='utf-8')
            arbol = ast.parse(codigo, filename=str(ruta_py))
            for nodo in ast.walk(arbol):
                if (
                    isinstance(nodo, ast.Call)
                    and isinstance(nodo.func, ast.Name)
                    and nodo.func.id == 'print'
                ):
                    relativa = ruta_py.relative_to(raiz_django)
                    archivos_con_print.append(f'{relativa}:{nodo.lineno}')

        self.assertEqual(
            archivos_con_print,
            [],
            f'Se encontraron llamadas a print() en: {archivos_con_print}',
        )

    def test_login_fallido_no_expone_contrasena_en_logs(self) -> None:
        """Verifica que un inicio de sesion fallido nunca registre claves."""
        usuario = crear_usuario('usuario_login_secreto')
        contrasena_secreta = 'ClaveUltraSecretaNoRegistrar#2026!'

        with self.assertLogs('usuarios', level='WARNING') as registros:
            respuesta = self.client.post(
                reverse('login'),
                {
                    'tipo_usuario': 'Pasajero',
                    'username': usuario.username,
                    'password': contrasena_secreta,
                },
            )
            respuesta_admin = self.client.post(
                reverse('administracion_iniciar_sesion'),
                {
                    'username': usuario.username,
                    'password': contrasena_secreta,
                },
            )

        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta_admin.status_code, 200)
        self.assertTrue(len(registros.output) >= 2)

        for linea_log in registros.output:
            self.assertNotIn(contrasena_secreta, linea_log)
            self.assertNotIn(CLAVE_PRUEBA_POR_DEFECTO, linea_log)
