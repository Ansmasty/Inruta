from datetime import timedelta
import unittest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ..models import RegistroEventoViaje, Viaje
from ..services import FiltrosDashboard, ServicioDashboard
from ..trazabilidad import registrar_evento_viaje


class TestTrazabilidadFechas(TestCase):
    """Los filtros por fecha del dashboard dependen de estos registros."""

    def setUp(self):
        self.conductor = get_user_model().objects.create_user(
            username='conductor',
            password='clave-segura-123',
            email='c@example.com',
            nombre_completo='Conductor',
            carrera='Ing',
            sede='Concepcion',
        )
        self.pasajero = get_user_model().objects.create_user(
            username='pasajero',
            password='clave-segura-123',
            email='p@example.com',
            nombre_completo='Pasajero',
            carrera='Ing',
            sede='Concepcion',
        )

    def _crear_viaje(self):
        self.client.login(username='conductor', password='clave-segura-123')
        self.client.post(
            reverse('RegistrarViaje'),
            {
                'origen': 'Coronel',
                'destino': 'Concepcion',
                'hora': '08:00',
                'cupos': 3,
            },
        )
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
        tipos = set(
            RegistroEventoViaje.objects.values_list('tipo_evento', flat=True)
        )
        assert RegistroEventoViaje.EVENTO_RESERVA in tipos
        assert RegistroEventoViaje.EVENTO_CANCELACION_RESERVA in tipos

    def test_eliminar_viaje_conserva_evento_con_resumen(self):
        viaje = self._crear_viaje()
        self.client.login(username='conductor', password='clave-segura-123')
        self.client.post(reverse('eliminar_viaje', args=[viaje.id]))
        evento = RegistroEventoViaje.objects.get(
            tipo_evento=RegistroEventoViaje.EVENTO_CANCELACION_VIAJE
        )
        assert evento.viaje == viaje
        assert evento.viaje.conductor.sede == 'Concepcion'

    def test_filtro_por_fecha_del_dashboard(self):
        self._crear_viaje()
        hoy = timezone.localdate()
        con_hoy = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=hoy, fecha_hasta=hoy)
        )
        assert con_hoy['resumen']['viajes_publicados'] == 1
        futuro = ServicioDashboard.obtener_metricas(
            FiltrosDashboard(fecha_desde=hoy + timedelta(days=1))
        )
        assert futuro['resumen']['viajes_publicados'] == 0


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
