import pytest
from django.urls import reverse
from django.test import Client
from django.contrib.auth import get_user_model
from datetime import date, datetime, timedelta, timezone as dt_timezone
from django.utils import timezone
from .models import Viaje, RegistroEventoViaje
from .services import FiltrosDashboard, ServicioDashboard
from .impacto_institucional import ServicioImpactoInstitucional
from .report_exports import construir_consulta_reporte
from django.test import TestCase

# Import necessary modules

# Setup the test class
class TestRegistrarViaje(TestCase):
    def setup_method(self):
        # Create a test client
        self.client = Client()
        # Create a test user
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpassword',
            nombre='Test User',
            email='testuser@example.com',
            carrera='Engineering',
            sede='Main Campus'
        )
        # Log in the test user
        self.client.login(username='testuser', password='testpassword')

    def test_registrar_viaje_success(self):
        # Simulate a POST request with valid data
        response = self.client.post(reverse('RegistrarViaje'), {
            'origen': 'Estacionamiento A',
            'destino': 'Edificio B',
            'hora': '08:00',
            'patente': 'ABC1234',
            'cupos': 4,
            'conductor_id': self.user.id
        })
        # Check the response
        assert response.status_code == 302  # Redirect status
        # Verify the Viaje object is created
        assert Viaje.objects.filter(conductor=self.user).exists()

    def test_registrar_viaje_missing_conductor_id(self):
        # Simulate a POST request without conductor ID
        response = self.client.post(reverse('RegistrarViaje'), {
            'origen': 'Estacionamiento A',
            'destino': 'Edificio B',
            'hora': '08:00',
            'patente': 'ABC1234',
            'cupos': 4
        })
        # Check the response
        assert response.status_code == 400  # Bad request status



class TestTrazabilidadFechas(TestCase):
    """Los filtros por fecha del dashboard dependen de estos registros."""

    def setUp(self):
        self.conductor = get_user_model().objects.create_user(
            username='conductor', password='clave-segura-123', email='c@example.com',
            nombre_completo='Conductor', carrera='Ing', sede='Concepcion',
        )
        self.pasajero = get_user_model().objects.create_user(
            username='pasajero', password='clave-segura-123', email='p@example.com',
            nombre_completo='Pasajero', carrera='Ing', sede='Concepcion',
        )

    def _crear_viaje(self):
        self.client.login(username='conductor', password='clave-segura-123')
        self.client.post(reverse('RegistrarViaje'), {
            'origen': 'Coronel', 'destino': 'Concepcion', 'hora': '08:00', 'cupos': 3,
        })
        self.client.logout()
        return Viaje.objects.get(conductor=self.conductor)

    def test_viaje_guarda_fecha_de_creacion_y_evento(self):
        viaje = self._crear_viaje()
        assert viaje.creado_en is not None
        evento = RegistroEventoViaje.objects.get(viaje=viaje)
        assert evento.tipo_evento == RegistroEventoViaje.EVENTO_CREACION
        assert evento.ocurrido_en is not None

    def test_reserva_y_cancelacion_quedan_registradas(self):
        viaje = self._crear_viaje()
        self.client.login(username='pasajero', password='clave-segura-123')
        self.client.get(reverse('reservar_viaje', args=[viaje.id]))
        self.client.get(reverse('cancelar_reserva', args=[viaje.id]))
        tipos = set(RegistroEventoViaje.objects.values_list('tipo_evento', flat=True))
        assert RegistroEventoViaje.EVENTO_RESERVA in tipos
        assert RegistroEventoViaje.EVENTO_CANCELACION_RESERVA in tipos

    def test_eliminar_viaje_conserva_evento_con_resumen(self):
        viaje = self._crear_viaje()
        self.client.login(username='conductor', password='clave-segura-123')
        self.client.get(reverse('eliminar_viaje', args=[viaje.id]))
        evento = RegistroEventoViaje.objects.get(tipo_evento=RegistroEventoViaje.EVENTO_CANCELACION_VIAJE)
        assert evento.viaje is None
        assert evento.detalles['sede'] == 'Concepcion'

    def test_filtro_por_fecha_del_dashboard(self):
        self._crear_viaje()
        hoy = timezone.localdate()
        con_hoy = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=hoy, fecha_hasta=hoy))
        assert con_hoy['resumen']['viajes_publicados'] == 1
        futuro = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=hoy + timedelta(days=1)))
        assert futuro['resumen']['viajes_publicados'] == 0


class TestNavbarAdministracion(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username='admin1', password='clave-segura-123', email='a@example.com',
            nombre_completo='Admin', carrera='-', sede='Concepcion', is_staff=True,
        )

    def test_navbar_enlaza_todas_las_vistas_admin(self):
        self.client.login(username='admin1', password='clave-segura-123')
        html = self.client.get(reverse('admin_dashboard')).content.decode()
        for nombre in ('admin_dashboard', 'admin_report_preview',
                       'admin_export_history', 'admin_ranking'):
            assert reverse(nombre) in html
        assert 'aria-current="page"' in html

    def test_navbar_no_aparece_sin_sesion_staff(self):
        html = self.client.get(reverse('admin_login')).content.decode()
        assert 'admin-nav-list' not in html

    def test_logout_admin_redirige_al_login_admin(self):
        self.client.login(username='admin1', password='clave-segura-123')
        respuesta = self.client.post(reverse('admin_logout'))
        assert respuesta.status_code == 302
        assert respuesta.url == reverse('admin_login')


class TestFechasZonaHoraria(TestCase):
    """Caso real: evento a las 22:46 en Chile = 01:46 UTC del dia siguiente.

    La BD guarda en UTC (correcto). Los filtros deben interpretar las fechas
    en hora de Chile sin depender de las tablas de zonas horarias de MySQL.
    """

    def setUp(self):
        conductor = get_user_model().objects.create_user(
            username='cond-tz', password='clave-segura-123', email='tz@example.com',
            nombre_completo='Conductor TZ', carrera='Ing', sede='Concepcion',
        )
        self.viaje = Viaje.objects.create(
            origen='Estacionamiento', destino='Lota', hora='23:30', cupos=3, conductor=conductor,
        )
        evento = RegistroEventoViaje.objects.create(
            viaje=self.viaje, usuario_actor=conductor,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        )
        momento_utc = datetime(2026, 10, 6, 1, 46, 22, tzinfo=dt_timezone.utc)
        RegistroEventoViaje.objects.filter(pk=evento.pk).update(ocurrido_en=momento_utc)
        Viaje.objects.filter(pk=self.viaje.pk).update(creado_en=momento_utc)

    def test_filtro_usa_el_dia_chileno_y_no_el_dia_utc(self):
        dia_chile = date(2026, 10, 5)
        dia_utc = date(2026, 10, 6)
        en_chile = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=dia_chile, fecha_hasta=dia_chile))
        en_utc = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=dia_utc, fecha_hasta=dia_utc))
        assert en_chile['resumen']['viajes_publicados'] == 1
        assert en_utc['resumen']['viajes_publicados'] == 0

    def test_serie_temporal_muestra_fecha_chilena(self):
        serie = ServicioDashboard.obtener_metricas(FiltrosDashboard())['serie_temporal']
        assert [fila['fecha_periodo'] for fila in serie] == [date(2026, 10, 5)]
        assert serie[0]['viajes_publicados'] == 1

    def test_reporte_exportable_respeta_el_dia_chileno(self):
        dia = date(2026, 10, 5)
        assert construir_consulta_reporte(FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)).count() == 1
        dia = date(2026, 10, 6)
        assert construir_consulta_reporte(FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia)).count() == 0

    def test_horarios_punta_respeta_el_dia_chileno(self):
        dia = date(2026, 10, 5)
        con = ServicioImpactoInstitucional.obtener_horarios_punta(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia))
        assert sum(fila['viajes'] for fila in con) == 1
        dia = date(2026, 10, 6)
        sin = ServicioImpactoInstitucional.obtener_horarios_punta(
            FiltrosDashboard(fecha_desde=dia, fecha_hasta=dia))
        assert sum(fila['viajes'] for fila in sin) == 0