from datetime import date, datetime, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.test import TestCase

from ..impacto_institucional import ServicioImpactoInstitucional
from ..models import RegistroEventoViaje, Viaje
from ..report_exports import construir_consulta_reporte
from ..services import FiltrosDashboard, ServicioDashboard


class TestFechasZonaHoraria(TestCase):
    """Caso real: evento a las 22:46 en Chile = 01:46 UTC del dia siguiente.

    La BD guarda en UTC (correcto). Los filtros deben interpretar las fechas
    en hora de Chile sin depender de las tablas de zonas horarias de MySQL.
    """

    def setUp(self):
        conductor = get_user_model().objects.create_user(
            username='cond-tz',
            password='clave-segura-123',
            email='tz@example.com',
            nombre_completo='Conductor TZ',
            carrera='Ing',
            sede='Concepcion',
        )
        self.viaje = Viaje.objects.create(
            origen='Estacionamiento',
            destino='Lota',
            hora='23:30',
            cupos=3,
            conductor=conductor,
        )
        evento = RegistroEventoViaje.objects.create(
            viaje=self.viaje,
            usuario_actor=conductor,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        )
        momento_utc = datetime(
            2026, 10, 6, 1, 46, 22, tzinfo=dt_timezone.utc
        )
        RegistroEventoViaje.objects.filter(pk=evento.pk).update(
            ocurrido_en=momento_utc
        )
        Viaje.objects.filter(pk=self.viaje.pk).update(creado_en=momento_utc)

    def test_filtro_usa_el_dia_chileno_y_no_el_dia_utc(self):
        dia_chile = date(2026, 10, 5)
        dia_utc = date(2026, 10, 6)
        en_chile = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=dia_chile, fecha_hasta=dia_chile)
        )
        en_utc = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=dia_utc, fecha_hasta=dia_utc)
        )
        assert en_chile['resumen']['viajes_publicados'] == 1
        assert en_utc['resumen']['viajes_publicados'] == 0

    def test_serie_temporal_muestra_fecha_chilena(self):
        serie = ServicioDashboard.obtener_metricas(FiltrosDashboard())[
            'serie_temporal'
        ]
        assert [fila['fecha_periodo'] for fila in serie] == [date(2026, 10, 5)]
        assert serie[0]['viajes_publicados'] == 1

    def test_reporte_exportable_respeta_el_dia_chileno(self):
        dia = date(2026, 10, 5)
        consulta_5 = construir_consulta_reporte(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)
        )
        assert consulta_5.count() == 1
        dia = date(2026, 10, 6)
        consulta_6 = construir_consulta_reporte(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)
        )
        assert consulta_6.count() == 0

    def test_horarios_punta_respeta_el_dia_chileno(self):
        dia = date(2026, 10, 5)
        con = ServicioImpactoInstitucional.obtener_horarios_punta(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)
        )
        assert sum(fila['viajes'] for fila in con) == 1
        dia = date(2026, 10, 6)
        sin = ServicioImpactoInstitucional.obtener_horarios_punta(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)
        )
        assert sum(fila['viajes'] for fila in sin) == 0
