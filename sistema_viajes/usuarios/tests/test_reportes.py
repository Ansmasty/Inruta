"""Pruebas de caracterizacion para usuarios/report_exports.py (3.2)."""
import builtins
import csv
import io
from unittest.mock import patch

from django.test import TestCase

from .. import report_exports
from ..models import HistorialExportacion, RegistroEventoViaje
from ..referencias import crear_referencia_usuario
from ..services import FiltrosDashboard
from .datos_panel import (
    FECHA_DIA_1,
    FECHA_DIA_2,
    MOMENTO_FIJO_SANTIAGO,
    construir_escenario_panel,
    crear_evento_fijo,
)


class PruebasCaracterizacionReportes(TestCase):
    """Congela previsualizacion, CSV, PDF y errores de report_exports.py."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Puebla el escenario determinista una sola vez."""
        cls.escenario = construir_escenario_panel()

    def test_previsualizar_reporte_y_conversion_json_segura(self) -> None:
        """Verifica estructura y valores de previsualizar_reporte."""
        filtros = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_2,
            sede='Temuco',
        )
        vista_previa = report_exports.previsualizar_reporte(
            filtros, self.escenario.administrador
        )
        self.assertEqual(
            vista_previa['periodo'],
            {'desde': '2026-10-05', 'hasta': '2026-10-06'},
        )
        self.assertEqual(vista_previa['cantidad_registros'], 3)
        self.assertEqual(
            vista_previa['administrador_id'],
            self.escenario.administrador.pk,
        )
        self.assertEqual(
            vista_previa['formatos_disponibles'],
            [
                HistorialExportacion.FORMATO_CSV,
                HistorialExportacion.FORMATO_PDF,
            ],
        )
        self.assertIsInstance(
            vista_previa['resumen']['ocupacion']['porcentaje'], str
        )

        # Verifica _convertir_json_seguro con listas
        convertido = report_exports._convertir_json_seguro([FECHA_DIA_1])
        self.assertEqual(convertido, ['2026-10-05'])

    def test_exportar_reporte_csv_contenido_exacto_y_auditoria(self) -> None:
        """Verifica BOM, cabeceras, filas anonimizadas y registro en BD."""
        # Evento huerfano sin viaje ni afectado para cubrir ramas vacias
        crear_evento_fijo(
            None,
            RegistroEventoViaje.EVENTO_CREACION,
            MOMENTO_FIJO_SANTIAGO,
            actor=None,
            afectado=None,
        )

        filtros = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_1,
            sede='Temuco',
        )
        respuesta = report_exports.exportar_reporte(
            filtros,
            self.escenario.administrador,
            'Auditoria trimestral Temuco',
            HistorialExportacion.FORMATO_CSV,
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsInstance(respuesta, report_exports.StreamingHttpResponse)
        self.assertEqual(
            respuesta['Content-Type'], 'text/csv; charset=utf-8'
        )
        self.assertEqual(
            respuesta['Content-Disposition'],
            'attachment; filename="reporte_institucional.csv"',
        )

        contenido = respuesta.getvalue().decode('utf-8')
        self.assertTrue(contenido.startswith('\ufeff'))
        lector = list(csv.reader(io.StringIO(contenido.lstrip('\ufeff'))))
        self.assertEqual(
            lector[0],
            [
                'fecha',
                'evento',
                'sede',
                'ruta',
                'usuario_actor_ref',
                'usuario_afectado_ref',
            ],
        )
        self.assertEqual(len(lector), 4)

        ref_cond = crear_referencia_usuario(
            self.escenario.conductor_temuco.id
        )
        ref_pas = crear_referencia_usuario(
            self.escenario.pasajero_3.id
        )
        self.assertEqual(
            lector[1],
            [
                '2026-10-05T08:00:00-03:00',
                'Creacion de viaje',
                'Temuco',
                'Temuco -> Padre Las Casas',
                ref_cond,
                '',
            ],
        )
        self.assertEqual(
            lector[2],
            [
                '2026-10-05T08:00:00-03:00',
                'Reserva de viaje',
                'Temuco',
                'Temuco -> Padre Las Casas',
                ref_pas,
                ref_pas,
            ],
        )
        self.assertEqual(
            lector[3],
            [
                '2026-10-05T08:00:00-03:00',
                'Termino de viaje',
                'Temuco',
                'Temuco -> Padre Las Casas',
                ref_cond,
                '',
            ],
        )

        # Verifica fila de evento sin viaje (row.viaje=None)
        evento_sin_viaje = RegistroEventoViaje.objects.filter(
            viaje__isnull=True
        ).first()
        assert evento_sin_viaje is not None
        fila_vacia = report_exports._crear_fila_csv(evento_sin_viaje)
        self.assertEqual(fila_vacia[2], '')
        self.assertEqual(fila_vacia[3], '')
        self.assertEqual(fila_vacia[4], '')
        self.assertEqual(fila_vacia[5], '')

        historial = HistorialExportacion.objects.filter(
            formato=HistorialExportacion.FORMATO_CSV
        ).first()
        self.assertIsNotNone(historial)
        assert historial is not None
        self.assertEqual(historial.cantidad_registros, 3)
        self.assertEqual(
            historial.estado, HistorialExportacion.ESTADO_COMPLETADA
        )

    def test_exportar_reporte_pdf_contenido_y_registro_historial(
        self,
    ) -> None:
        """Verifica que el PDF comienza con %PDF y registra exportacion."""
        filtros = FiltrosDashboard(
            fecha_desde=FECHA_DIA_1,
            fecha_hasta=FECHA_DIA_2,
            rol='pasajero',
            estado_viaje='activo',
        )
        respuesta = report_exports.exportar_reporte(
            filtros,
            self.escenario.administrador,
            'Reporte PDF de reservas activas',
            HistorialExportacion.FORMATO_PDF,
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsInstance(respuesta, report_exports.FileResponse)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertEqual(
            respuesta['Content-Disposition'],
            'attachment; filename="reporte_institucional.pdf"',
        )
        contenido = respuesta.getvalue()
        self.assertTrue(contenido.startswith(b'%PDF'))

        historial = HistorialExportacion.objects.filter(
            formato=HistorialExportacion.FORMATO_PDF
        ).first()
        self.assertIsNotNone(historial)
        assert historial is not None
        self.assertEqual(historial.cantidad_registros, 2)
        self.assertEqual(
            historial.nombre_archivo, 'reporte_institucional.pdf'
        )

    def test_exportaciones_fallidas_y_filtros_no_soportados(self) -> None:
        """Verifica errores por formato invalido, institucion o sin PDF."""
        filtros_cond = FiltrosDashboard(rol='conductor')
        self.assertGreater(
            report_exports.construir_consulta_reporte(filtros_cond).count(),
            0,
        )

        with self.assertRaises(ValueError) as ctx_fmt:
            report_exports.exportar_reporte(
                FiltrosDashboard(),
                self.escenario.administrador,
                'Proposito',
                'xlsx',
            )
        self.assertEqual(
            str(ctx_fmt.exception), 'El formato debe ser csv o pdf.'
        )

        with self.assertRaises(NotImplementedError):
            report_exports.construir_consulta_reporte(
                FiltrosDashboard(institucion='INACAP')
            )

        import_real = builtins.__import__

        def simular_sin_reportlab(name: str, *args: object, **kwargs: object):
            if name.startswith('reportlab'):
                raise ImportError('No module named reportlab')
            return import_real(name, *args, **kwargs)

        with patch.object(
            builtins, '__import__', side_effect=simular_sin_reportlab
        ):
            with self.assertRaises(RuntimeError) as ctx_rl:
                report_exports.exportar_reporte_pdf(
                    FiltrosDashboard(),
                    self.escenario.administrador,
                    'Proposito',
                )
            self.assertEqual(
                str(ctx_rl.exception),
                'La exportacion PDF requiere instalar reportlab.',
            )
