"""Pruebas unitarias de desduplicacion y modularizacion JS (Modulo M3)."""
from __future__ import annotations

from pathlib import Path
import re

from django.conf import settings
from django.test import SimpleTestCase


class PruebasJavaScriptModularM3(SimpleTestCase):
    """Valida la extraccion de JS inline, modulos ES y ausencia de CDN."""

    RUTA_TEMPLATES = (
        Path(settings.BASE_DIR) / 'usuarios' / 'templates'
    )
    RUTA_STATIC_JS = (
        Path(settings.BASE_DIR) / 'static' / 'js'
    )

    MODULOS_ES_REQUERIDOS = [
        'nucleo/csrf.js',
        'nucleo/http.js',
        'accesibilidad/modo_claro.js',
        'accesibilidad/asistente_voz.js',
        'navegacion/menu_desplegable.js',
        'cuentas/inicio_sesion.js',
        'cuentas/registro.js',
        'cuentas/perfil.js',
        'cuentas/recuperacion.js',
        'administracion/ranking.js',
        'viajes/destinos_conductor.js',
        'viajes/mapa_pasajero.js',
        'viajes/inicio_pasajero.js',
    ]

    def test_ausencia_directorio_usuarios_static(self) -> None:
        """Verifica que no exista un segundo directorio static en usuarios."""
        ruta_obsoleta = Path(settings.BASE_DIR) / 'usuarios' / 'static'
        self.assertFalse(
            ruta_obsoleta.exists(),
            f'El directorio {ruta_obsoleta} no debe existir.',
        )

    def test_todas_las_plantillas_sin_bloques_script_inline(self) -> None:
        """Verifica que todas las plantillas no contengan JS incrustado."""
        patron_script = re.compile(
            r'<script(?![^>]*\bsrc\s*=)'
            r'(?![^>]*\btype\s*=\s*["\']application/json["\'])[^>]*>'
            r'(.*?)</script>',
            re.DOTALL | re.IGNORECASE,
        )

        archivos_plantilla = list(self.RUTA_TEMPLATES.glob('**/*.html'))
        self.assertGreater(
            len(archivos_plantilla),
            0,
            'No se encontraron plantillas para inspeccionar.',
        )

        for ruta_plantilla in archivos_plantilla:
            contenido = ruta_plantilla.read_text(encoding='utf-8')
            coincidencias = patron_script.findall(contenido)

            scripts_con_contenido = [
                bloque.strip()
                for bloque in coincidencias
                if bloque.strip()
            ]

            self.assertEqual(
                scripts_con_contenido,
                [],
                f'La plantilla {ruta_plantilla.name} contiene JS inline '
                f'no permitido: {scripts_con_contenido}',
            )

    def test_ninguna_plantilla_referencia_blob_storage(self) -> None:
        """Verifica la erradicacion total de inrutastoreacc.blob en HTML."""
        cadena_prohibida = 'inrutastoreacc.blob.core.windows.net'
        archivos_plantilla = list(self.RUTA_TEMPLATES.glob('**/*.html'))
        self.assertGreater(
            len(archivos_plantilla),
            0,
            'No se encontraron plantillas para inspeccionar.',
        )

        for ruta_plantilla in archivos_plantilla:
            contenido = ruta_plantilla.read_text(encoding='utf-8')
            self.assertNotIn(
                cadena_prohibida,
                contenido,
                f'La plantilla {ruta_plantilla.name} referencia la CDN '
                f'prohibida {cadena_prohibida}.',
            )

    def test_existencia_modulos_es_y_ausencia_console_log(self) -> None:
        """Verifica existencia de modulos ES y ausencia de console.log."""
        for rel_modulo in self.MODULOS_ES_REQUERIDOS:
            ruta_modulo = self.RUTA_STATIC_JS / rel_modulo
            self.assertTrue(
                ruta_modulo.is_file(),
                f'El modulo ES requerido {rel_modulo} no existe en '
                f'{self.RUTA_STATIC_JS}.',
            )

            contenido = ruta_modulo.read_text(encoding='utf-8')
            self.assertNotIn(
                'console.log(',
                contenido,
                f'El modulo ES {rel_modulo} contiene console.log() activo.',
            )

    def test_vista_seguimiento_no_expone_patente_real(self) -> None:
        """Verifica que la plantilla de seguimiento no exponga patente real."""
        ruta_plantilla = (
            self.RUTA_TEMPLATES / 'viajes' / 'seguimiento_pasajero.html'
        )
        contenido = ruta_plantilla.read_text(encoding='utf-8')
        self.assertNotIn(
            'data-patente-real',
            contenido,
            'seguimiento_pasajero.html contiene data-patente-real.',
        )
        self.assertNotIn(
            '{{ patente_real }}',
            contenido,
            'seguimiento_pasajero.html contiene {{ patente_real }}.',
        )

    def test_botones_cancelar_reserva_atributos_requeridos(self) -> None:
        """Valida que los botones de cancelacion posean clase y data-url."""
        plantilla_inicio = (
            self.RUTA_TEMPLATES / 'viajes' / 'inicio_pasajero.html'
        )
        contenido_inicio = plantilla_inicio.read_text(encoding='utf-8')
        self.assertIn('btn-cancelar-reserva', contenido_inicio)
        self.assertIn("data-url=\"{% url 'cancelar_reserva'", contenido_inicio)
        self.assertIn('js/viajes/inicio_pasajero.js', contenido_inicio)

        plantilla_seguimiento = (
            self.RUTA_TEMPLATES / 'viajes' / 'seguimiento_pasajero.html'
        )
        contenido_seg = plantilla_seguimiento.read_text(encoding='utf-8')
        self.assertIn('btn-cancelar-reserva', contenido_seg)
        self.assertIn("data-url=\"{% url 'cancelar_reserva'", contenido_seg)

    def test_plantilla_recuperacion_modular(self) -> None:
        """Valida que la plantilla de recuperacion use modulo ES."""
        plantilla = (
            self.RUTA_TEMPLATES / 'cuentas' / 'recuperacion_contrasena.html'
        )
        contenido = plantilla.read_text(encoding='utf-8')
        self.assertIn('cuentas/recuperacion.js', contenido)
        self.assertIn('toggle-password', contenido)
        self.assertNotIn('js/script.js', contenido)
        self.assertNotIn('js/scriptAlertas.js', contenido)
