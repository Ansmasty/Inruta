import pytest
from django.urls import reverse
from django.test import Client
from django.contrib.auth import get_user_model
from datetime import date, datetime, timedelta, timezone as dt_timezone
from django.utils import timezone
from .models import Viaje, RegistroEventoViaje, ReservaViaje
from .services import FiltrosDashboard, ServicioDashboard
from .impacto_institucional import ServicioImpactoInstitucional
from .report_exports import construir_consulta_reporte
from django.core.exceptions import ValidationError
from django.test import TestCase
from .validators import validar_nombre_completo
import unittest
from unittest.mock import patch
from django.db import connection, DatabaseError, IntegrityError, transaction
from .trazabilidad import registrar_evento_viaje
from . import servicios_viaje

# Import necessary modules

# Setup the test class
class TestRegistrarViaje(TestCase):
    def setUp(self):
        # Create a test client
        self.client = Client()
        # Create a test user
        self.user = get_user_model().objects.create_user(
            username='testuser',
            password='testpassword',
            nombre_completo='Test User',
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
        # Desconectar usuario para simular falta de conductor
        self.client.logout()
        response = self.client.post(reverse('RegistrarViaje'), {
            'origen': 'Estacionamiento A',
            'destino': 'Edificio B',
            'hora': '08:00',
            'patente': 'ABC1234',
            'cupos': 4
        })
        # Debe redirigir al login o mostrar vista con error
        assert response.status_code in (200, 302)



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
        self.client.post(reverse('reservar_viaje', args=[viaje.id]))
        self.client.post(reverse('cancelar_reserva', args=[viaje.id]))
        tipos = set(RegistroEventoViaje.objects.values_list('tipo_evento', flat=True))
        assert RegistroEventoViaje.EVENTO_RESERVA in tipos
        assert RegistroEventoViaje.EVENTO_CANCELACION_RESERVA in tipos

    def test_eliminar_viaje_conserva_evento_con_resumen(self):
        viaje = self._crear_viaje()
        self.client.login(username='conductor', password='clave-segura-123')
        self.client.post(reverse('eliminar_viaje', args=[viaje.id]))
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


class PruebasEliminacionActivarViaje(TestCase):
    """Pruebas de regresion por eliminacion de endpoint activar_viaje."""

    def setUp(self) -> None:
        """Configura el usuario conductor y su viaje para pruebas."""
        self.conductor = get_user_model().objects.create_user(
            username='conductor_pruebas_a2',
            password='clave-segura-123',
            email='conductor_a2@example.com',
            nombre_completo='Conductor Pruebas A2',
            carrera='Ingenieria',
            sede='Concepcion',
        )
        self.viaje = Viaje.objects.create(
            origen='Estacionamiento Principal',
            destino='Centro Concepcion',
            hora='08:30',
            cupos=3,
            conductor=self.conductor,
        )

    def test_peticion_post_a_activar_viaje_devuelve_404(self) -> None:
        """Verifica que POST a '/activar_viaje/<id>/' retorne 404."""
        self.client.login(
            username=self.conductor.username,
            password='clave-segura-123',
        )
        url_obsoleta: str = f'/activar_viaje/{self.viaje.id}/'
        respuesta = self.client.post(
            url_obsoleta,
            data='{"activo": true}',
            content_type='application/json',
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_vista_destinos_no_renderiza_input_activar_viaje(self) -> None:
        """Verifica que destinos no renderice input-activar-viaje."""
        self.client.login(
            username=self.conductor.username,
            password='clave-segura-123',
        )
        respuesta = self.client.get(reverse('destinoConductor'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'input-activar-viaje')
        self.assertNotContains(
            respuesta,
            f'id="viaje-activo-{self.viaje.id}"',
        )


class PruebasValidacionNombreCompleto(TestCase):
    """Pruebas de validacion de nombre completo y prevencion de XSS."""

    def test_registro_con_payload_xss_es_rechazado(self) -> None:
        """Un intento de registro con carga XSS debe ser rechazado."""
        datos = {
            'username': 'usuario_xss',
            'nombre_completo': '<img src=x onerror=alert(1)>',
            'email': 'xss@inacapmail.cl',
            'password': 'Password123!',
            'password2': 'Password123!',
            'carrera': 'Informatica',
            'sede': 'Concepcion',
        }
        respuesta = self.client.post(
            reverse('RegistrarUsuario'),
            data=datos,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.json()['success'])
        self.assertFalse(
            get_user_model().objects.filter(username='usuario_xss').exists()
        )

    def test_registro_con_nombre_valido_es_aceptado(self) -> None:
        """Un nombre valido con tildes, espacios y guiones es aceptado."""
        datos = {
            'username': 'maria_jose',
            'nombre_completo': "María José O'Higgins-Pérez",
            'email': 'mariajose@inacapmail.cl',
            'password': 'Password123!',
            'password2': 'Password123!',
            'carrera': 'Informatica',
            'sede': 'Concepcion',
        }
        respuesta = self.client.post(
            reverse('RegistrarUsuario'),
            data=datos,
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()['success'])
        self.assertTrue(
            get_user_model().objects.filter(username='maria_jose').exists()
        )

    def test_validar_nombre_completo_vacio_lanza_error(self) -> None:
        """Un nombre vacio o con solo espacios debe lanzar ValidationError."""
        with self.assertRaises(ValidationError):
            validar_nombre_completo('')
        with self.assertRaises(ValidationError):
            validar_nombre_completo('   ')

    def test_validar_nombre_completo_101_caracteres_lanza_error(self) -> None:
        """Un nombre de mas de 100 caracteres debe lanzar ValidationError."""
        with self.assertRaises(ValidationError):
            validar_nombre_completo('A' * 101)

    def test_validar_nombre_completo_caracteres_prohibidos_lanza_error(
        self
    ) -> None:
        """Caracteres prohibidos (<, >, &, digitos) lanzan ValidationError."""
        caracteres_invalidos = [
            'Juan123',
            'Pedro <admin>',
            'Ana & Maria',
            'Carlos/Gomez',
            'Luis"Alberto',
        ]
        for nombre in caracteres_invalidos:
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValidationError):
                    validar_nombre_completo(nombre)


class PruebasRegistroEventoViaje(TestCase):
    """Pruebas de robustez transaccional para registrar_evento_viaje."""

    def setUp(self) -> None:
        """Configura los usuarios y el viaje de prueba."""
        self.conductor = get_user_model().objects.create_user(
            username='conductor_trazabilidad',
            password='clave-segura-123',
            email='conductor_traz@example.com',
            nombre_completo='Conductor Trazabilidad',
            carrera='Ingenieria',
            sede='Concepcion',
        )
        self.pasajero = get_user_model().objects.create_user(
            username='pasajero_trazabilidad',
            password='clave-segura-123',
            email='pasajero_traz@example.com',
            nombre_completo='Pasajero Trazabilidad',
            carrera='Informatica',
            sede='Concepcion',
        )
        self.viaje = Viaje.objects.create(
            origen='Estacionamiento Central',
            destino='Campus Norte',
            hora='08:30',
            cupos=3,
            conductor=self.conductor,
        )

    def test_registro_evento_exitoso(self) -> None:
        """Verifica la creacion correcta del evento con todos sus campos."""
        evento = registrar_evento_viaje(
            viaje=self.viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
            actor=self.conductor,
            afectado=self.pasajero,
            motivo='Reserva confirmada',
            cupos_solicitados=1,
        )
        self.assertIsNotNone(evento)
        assert evento is not None
        self.assertEqual(evento.viaje, self.viaje)
        self.assertEqual(evento.usuario_actor, self.conductor)
        self.assertEqual(evento.usuario_afectado, self.pasajero)
        self.assertEqual(
            evento.tipo_evento,
            RegistroEventoViaje.EVENTO_RESERVA,
        )
        self.assertEqual(evento.detalles.get('motivo'), 'Reserva confirmada')
        self.assertEqual(evento.detalles.get('cupos_solicitados'), 1)

    def test_fallo_en_creacion_devuelve_none_y_registra_log_error(
        self
    ) -> None:
        """Si create falla, devuelve None, no lanza error y emite log ERROR."""
        with patch.object(
            RegistroEventoViaje.objects,
            'create',
            side_effect=DatabaseError('Error simulado de base de datos'),
        ):
            with self.assertLogs(
                'usuarios.trazabilidad', level='ERROR'
            ) as logs:
                resultado = registrar_evento_viaje(
                    viaje=self.viaje,
                    tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
                    actor=self.conductor,
                )
        self.assertIsNone(resultado)
        self.assertTrue(
            any(
                'No se pudo registrar el evento' in mensaje
                for mensaje in logs.output
            )
        )

    @unittest.skipUnless(
        connection.vendor == 'mysql',
        'Requiere motor MySQL para verificar fallo por longitud de columna.',
    )
    def test_fallo_bd_en_transaccion_exterior_no_rompe_consultas(
        self
    ) -> None:
        """Un error real de BD en el savepoint no rompe la transaccion."""
        with transaction.atomic():
            tipo_invalido: str = 'x' * 100
            resultado = registrar_evento_viaje(
                viaje=self.viaje,
                tipo_evento=tipo_invalido,
                actor=self.conductor,
            )
            self.assertIsNone(resultado)
            total_viajes = Viaje.objects.count()
            self.assertGreaterEqual(total_viajes, 1)

class PruebasCicloVidaReservas(TestCase):
    """Pruebas unitarias e integracion de unificacion de reservas (A5)."""

    def setUp(self) -> None:
        """Configura conductor, pasajeros y viaje para pruebas."""
        self.conductor = get_user_model().objects.create_user(
            username='conductor_a5',
            password='clave-segura-123',
            email='conductor_a5@example.com',
            nombre_completo='Conductor A5',
            carrera='Ingenieria',
            sede='Concepcion',
        )
        self.pasajero1 = get_user_model().objects.create_user(
            username='pasajero1_a5',
            password='clave-segura-123',
            email='pasajero1_a5@example.com',
            nombre_completo='Pasajero Uno A5',
            carrera='Informatica',
            sede='Concepcion',
        )
        self.pasajero2 = get_user_model().objects.create_user(
            username='pasajero2_a5',
            password='clave-segura-123',
            email='pasajero2_a5@example.com',
            nombre_completo='Pasajero Dos A5',
            carrera='Mecanica',
            sede='Concepcion',
        )
        self.viaje = Viaje.objects.create(
            origen='Campus Concepcion',
            destino='San Pedro de la Paz',
            hora='08:30',
            cupos=1,
            conductor=self.conductor,
        )

    def test_no_permitir_reservar_si_cupos_es_cero(self) -> None:
        """1. No permitir reservar si cupos == 0."""
        reserva1 = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero1
        )
        self.assertEqual(reserva1.estado, ReservaViaje.Estado.PENDIENTE)
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 0)

        with self.assertRaises(ValidationError) as ctx:
            servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero2)
        self.assertIn(
            "No quedan cupos disponibles",
            str(ctx.exception),
        )

    def test_imposibilidad_de_crear_dos_solicitudes_activas_mismo_viaje(
        self,
    ) -> None:
        """2. Imposibilidad de que un pasajero cree 2 solicitudes activas."""
        self.viaje.cupos = 3
        self.viaje.save()

        reserva = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero1
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.PENDIENTE)

        with self.assertRaises(ValidationError) as ctx:
            servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero1)
        self.assertIn("solicitud pendiente", str(ctx.exception))

        servicios_viaje.aceptar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero1.id
        )

        with self.assertRaises(ValidationError) as ctx2:
            servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero1)
        self.assertIn("cupo confirmado", str(ctx2.exception))

    def test_transicion_completa_pendiente_reservado_descendido_confirmado(
        self,
    ) -> None:
        """3. Transicion: pendiente->reservado->descendido->confirmado."""
        reserva = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero1, punto_bajada='Paradero Central'
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.PENDIENTE)
        self.assertIsNone(reserva.bajado_en)
        self.assertIsNone(reserva.confirmado_en)

        reserva = servicios_viaje.aceptar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero1.id
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.RESERVADO)

        reserva = servicios_viaje.marcar_pasajero_descendido(
            self.viaje.id, self.conductor, self.pasajero1.id
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.DESCENDIDO)
        self.assertIsNotNone(reserva.bajado_en)

        reserva = servicios_viaje.confirmar_llegada_pasajero(
            self.viaje.id, self.pasajero1
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.CONFIRMADO)
        self.assertIsNotNone(reserva.confirmado_en)

        reserva_reiterada = servicios_viaje.confirmar_llegada_pasajero(
            self.viaje.id, self.pasajero1
        )
        self.assertEqual(
            reserva_reiterada.estado, ReservaViaje.Estado.CONFIRMADO
        )

    def test_cancelacion_y_rechazo_restituyen_cupos_atomicamente(
        self,
    ) -> None:
        """4. Cancelacion y rechazo restituyen cupos (+1) de forma atomica."""
        self.viaje.cupos = 2
        self.viaje.save()

        # Caso A: Cancelacion de solicitud pendiente por pasajero
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero1)
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 1)

        _, penalizado = servicios_viaje.cancelar_reserva_pasajero(
            self.viaje.id, self.pasajero1
        )
        self.assertFalse(penalizado)
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 2)
        reserva_cancelada = ReservaViaje.objects.filter(
            viaje=self.viaje, pasajero=self.pasajero1
        ).first()
        self.assertIsNotNone(reserva_cancelada)
        self.assertEqual(
            reserva_cancelada.estado, ReservaViaje.Estado.CANCELADO
        )

        # Caso B: Rechazo de solicitud por el conductor
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero2)
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 1)

        reserva_rechazada = servicios_viaje.rechazar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero2.id
        )
        self.assertEqual(
            reserva_rechazada.estado, ReservaViaje.Estado.RECHAZADO
        )
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 2)

        # Caso C: Cancelacion de reserva ya aceptada
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero2)
        servicios_viaje.aceptar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero2.id
        )
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 1)

        _, penalizado_aceptada = servicios_viaje.cancelar_reserva_pasajero(
            self.viaje.id, self.pasajero2
        )
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 2)

    def test_check_constraint_cupos_no_negativos_impide_cupos_menores_a_cero(
        self,
    ) -> None:
        """5. CheckConstraint de cupos no negativos impide cupos < 0 en BD."""
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Viaje.objects.create(
                    origen='Campus Concepcion',
                    destino='Talcahuano',
                    hora='09:00',
                    cupos=-1,
                    conductor=self.conductor,
                )

