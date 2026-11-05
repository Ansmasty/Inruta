from datetime import timedelta
import threading
import unittest

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connections, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import resolve, reverse
from django.utils import timezone

from .. import servicios_viaje
from ..models import (
    Alerta,
    HistorialCancelacionViaje,
    RegistroEventoViaje,
    ReservaViaje,
    Viaje,
)
from .utilidades import (
    crear_conductor,
    crear_reserva,
    crear_usuario,
    crear_viaje,
)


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
        self.assertEqual(
            ReservaViaje.objects.filter(
                viaje=self.viaje, pasajero=self.pasajero2
            ).count(),
            1,
        )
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


class PruebasEnlacesAlertas(TestCase):
    """Pruebas de resolucion de enlaces de accion en alertas de viaje (A8)."""

    def setUp(self) -> None:
        """Configura conductor, pasajero y viaje programado."""
        modelo_usuario = get_user_model()
        self.conductor = modelo_usuario.objects.create_user(
            username='conductor_alertas_a8',
            password='clave-segura-123',
            nombre_completo='Conductor Alertas A8',
            email='conductor_al_a8@inacapmail.cl',
            carrera='Ingenieria en Informatica',
            sede='Concepción-Talcahuano',
        )
        self.pasajero = modelo_usuario.objects.create_user(
            username='pasajero_alertas_a8',
            password='clave-segura-123',
            nombre_completo='Pasajero Alertas A8',
            email='pasajero_al_a8@inacapmail.cl',
            carrera='Analista Programador',
            sede='Concepción-Talcahuano',
        )
        self.viaje = Viaje.objects.create(
            origen='Estacionamiento Principal',
            destino='San Pedro de la Paz',
            hora='18:30',
            cupos=3,
            conductor=self.conductor,
        )

    def test_funciones_auxiliares_resuelven_a_vistas_correctas(self) -> None:
        """Los enlaces auxiliares resuelven a sus rutas y no al 404."""
        enlace_pasajero = servicios_viaje._enlace_seguimiento_pasajero(
            self.viaje.id
        )
        coincidencia_pasajero = resolve(enlace_pasajero)
        self.assertEqual(
            coincidencia_pasajero.url_name,
            'seguimiento_pasajero',
        )
        self.assertNotEqual(
            coincidencia_pasajero.url_name,
            'pagina_no_encontrada',
        )

        enlace_conductor = servicios_viaje._enlace_viaje_activo_conductor(
            self.viaje.id
        )
        coincidencia_conductor = resolve(enlace_conductor)
        self.assertEqual(
            coincidencia_conductor.url_name,
            'viaje_activo_conductor',
        )
        self.assertNotEqual(
            coincidencia_conductor.url_name,
            'pagina_no_encontrada',
        )

    def test_flujo_completo_genera_alertas_con_enlaces_validos(self) -> None:
        """Reservar, aceptar, iniciar, partir y terminar crean rutas."""
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero)
        servicios_viaje.aceptar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero.id
        )
        servicios_viaje.iniciar_viaje(self.viaje.id, self.conductor)
        servicios_viaje.partir_en_viaje(self.viaje.id, self.conductor)
        servicios_viaje.marcar_pasajero_descendido(
            self.viaje.id, self.conductor, self.pasajero.id
        )
        servicios_viaje.terminar_viaje(self.viaje.id, self.conductor)

        alertas_con_enlace = Alerta.objects.filter(viaje=self.viaje).exclude(
            enlace_accion=''
        )
        self.assertGreaterEqual(alertas_con_enlace.count(), 5)

        for alerta in alertas_con_enlace:
            with self.subTest(tipo=alerta.tipo, enlace=alerta.enlace_accion):
                coincidencia = resolve(alerta.enlace_accion)
                self.assertNotEqual(
                    coincidencia.url_name,
                    'pagina_no_encontrada',
                )
                self.assertIn(
                    coincidencia.url_name,
                    ('seguimiento_pasajero', 'viaje_activo_conductor'),
                )


class PruebasCaracterizacionServiciosViaje(TestCase):
    """Pruebas exhaustivas de caracterizacion para servicios_viaje.py."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Crea usuarios y viaje base una sola vez para toda la clase."""
        cls.conductor = crear_conductor(
            username='conductor_srv',
            nombre_completo='Carlos Conductor',
            carrera='Ingenieria Civil',
        )
        cls.otro_conductor = crear_conductor(
            username='otro_conductor_srv',
            nombre_completo='Mario Externo',
        )
        cls.pasajero1 = crear_usuario(
            username='pasajero1_srv',
            nombre_completo='Elena Pasajera',
            carrera='Enfermeria',
        )
        cls.pasajero2 = crear_usuario(
            username='pasajero2_srv',
            nombre_completo='Pedro Pasajero',
            carrera='Mecanica',
        )
        cls.viaje = crear_viaje(
            conductor=cls.conductor,
            origen='Estacionamiento Inacap',
            destino='Coronel Centro',
            hora='18:00',
            cupos=2,
        )

    def test_generar_hash_y_enviar_alerta_focalizada_deduplicacion(
        self,
    ) -> None:
        """enviar_alerta_focalizada crea la primera y omite el duplicado."""
        alerta1 = servicios_viaje.enviar_alerta_focalizada(
            usuario=self.pasajero1,
            titulo='Titulo Prueba',
            mensaje='Mensaje Prueba',
            tipo='sistema',
            viaje=self.viaje,
            prioridad='alta',
            enlace_accion='/destino/',
        )
        self.assertIsNotNone(alerta1)
        assert alerta1 is not None
        self.assertEqual(alerta1.usuario, self.pasajero1)
        self.assertEqual(alerta1.titulo, 'Titulo Prueba')
        self.assertEqual(alerta1.prioridad, 'alta')
        self.assertEqual(alerta1.enlace_accion, '/destino/')

        alerta_duplicada = servicios_viaje.enviar_alerta_focalizada(
            usuario=self.pasajero1,
            titulo='Titulo Prueba 2',
            mensaje='Mensaje Prueba 2',
            tipo='sistema',
            viaje=self.viaje,
        )
        self.assertIsNone(alerta_duplicada)
        self.assertEqual(
            Alerta.objects.filter(
                usuario=self.pasajero1, tipo='sistema'
            ).count(),
            1,
        )

    def test_generar_hash_alerta_con_momento_fijo(self) -> None:
        """Verifica que momento pre-calculado produce hash determinista."""
        from datetime import datetime
        import zoneinfo

        tz = zoneinfo.ZoneInfo('America/Santiago')
        momento_1 = datetime(2026, 10, 5, 8, 2, 0, tzinfo=tz)
        momento_2 = datetime(2026, 10, 5, 8, 4, 59, tzinfo=tz)
        momento_otro_bucket = datetime(2026, 10, 5, 8, 6, 0, tzinfo=tz)

        hash_1 = servicios_viaje.generar_hash_alerta(
            1, 'nuevo_viaje', 10, momento=momento_1
        )
        hash_2 = servicios_viaje.generar_hash_alerta(
            1, 'nuevo_viaje', 10, momento=momento_2
        )
        hash_3 = servicios_viaje.generar_hash_alerta(
            1, 'nuevo_viaje', 10, momento=momento_otro_bucket
        )

        self.assertEqual(hash_1, hash_2)
        self.assertNotEqual(hash_1, hash_3)

    def test_notificar_pasajeros_viaje_consultas_constantes_y_deduplicacion(
        self,
    ) -> None:
        """Demuestra 2 consultas constantes (SELECT+INSERT) y deduplicacion."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        pasajeros = [
            crear_usuario(
                username=f'pasajero_lote_{i}',
                email=f'pas_lote_{i}@inacapmail.cl',
                nombre_completo=f'Pasajero Lote {i}',
            )
            for i in range(1, 6)
        ]

        # 1. Caso lista vacia: 0 consultas
        with CaptureQueriesContext(connection) as ctx_vacio:
            servicios_viaje._notificar_pasajeros_viaje(
                self.viaje,
                [],
                'Vacio',
                'Mensaje',
                'sistema',
                'baja',
            )
        self.assertEqual(len(ctx_vacio.captured_queries), 0)

        # 2. Caso 2 pasajeros: exactamente 2 consultas (1 SELECT + 1 INSERT)
        with CaptureQueriesContext(connection) as ctx_dos:
            servicios_viaje._notificar_pasajeros_viaje(
                self.viaje,
                pasajeros[:2],
                'Notificacion 2',
                'Mensaje 2',
                'tipo_dos',
                'media',
            )
        self.assertEqual(len(ctx_dos.captured_queries), 2)
        self.assertEqual(
            Alerta.objects.filter(tipo='tipo_dos').count(), 2
        )

        # 3. Caso 5 pasajeros con 1 duplicado preexistente:
        alerta_previa = servicios_viaje.enviar_alerta_focalizada(
            usuario=pasajeros[0],
            titulo='Alerta Previa',
            mensaje='Mensaje Previo',
            tipo='tipo_cinco',
            viaje=self.viaje,
        )
        self.assertIsNotNone(alerta_previa)
        conteo_previo = Alerta.objects.filter(tipo='tipo_cinco').count()
        self.assertEqual(conteo_previo, 1)

        # Notificar a los 5 pasajeros con ese mismo tipo y viaje
        with CaptureQueriesContext(connection) as ctx_cinco:
            servicios_viaje._notificar_pasajeros_viaje(
                self.viaje,
                pasajeros,
                'Notificacion 5',
                'Mensaje 5',
                'tipo_cinco',
                'alta',
            )
        self.assertEqual(len(ctx_cinco.captured_queries), 2)

        # Se crearon solo 4 alertas nuevas (5 en total para tipo_cinco)
        conteo_final = Alerta.objects.filter(tipo='tipo_cinco').count()
        self.assertEqual(conteo_final, 5)

    def test_reservar_cupo_camino_feliz_evento_y_alerta(self) -> None:
        """Verifica estado, cupos, evento y alerta al reservar un cupo."""
        reserva = servicios_viaje.reservar_cupo(
            self.viaje.id,
            self.pasajero1,
            punto_bajada='Plaza Coronel',
        )
        self.viaje.refresh_from_db()
        self.assertEqual(reserva.estado, ReservaViaje.Estado.PENDIENTE)
        self.assertEqual(reserva.punto_bajada, 'Plaza Coronel')
        self.assertEqual(self.viaje.cupos, 1)

        evento = RegistroEventoViaje.objects.filter(
            viaje=self.viaje,
            tipo_evento=RegistroEventoViaje.EVENTO_RESERVA,
        ).first()
        self.assertIsNotNone(evento)
        assert evento is not None
        self.assertEqual(evento.usuario_actor, self.pasajero1)
        self.assertEqual(evento.usuario_afectado, self.pasajero1)
        self.assertEqual(evento.detalles.get('cupos_restantes'), 1)

        alerta = Alerta.objects.filter(
            usuario=self.conductor,
            viaje=self.viaje,
            tipo='solicitud_reserva',
        ).first()
        self.assertIsNotNone(alerta)
        assert alerta is not None
        self.assertEqual(alerta.titulo, 'Nueva solicitud de reserva')
        self.assertIn('Elena Pasajera (Enfermeria)', alerta.mensaje)
        self.assertEqual(alerta.prioridad, 'alta')
        self.assertEqual(
            alerta.enlace_accion,
            reverse('viaje_activo_conductor', args=[self.viaje.id]),
        )

    def test_reservar_cupo_errores_validacion(self) -> None:
        """Cubre viaje inexistente, propio viaje y estados no programados."""
        with self.assertRaises(ValidationError) as ctx_inexistente:
            servicios_viaje.reservar_cupo(999999, self.pasajero1)
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_inexistente.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_propio:
            servicios_viaje.reservar_cupo(self.viaje.id, self.conductor)
        self.assertIn(
            'No puedes reservar un cupo en tu propio viaje.',
            ctx_propio.exception.messages,
        )

        for estado_invalido in (
            Viaje.ESTADO_INICIADO,
            Viaje.ESTADO_EN_VIAJE,
            Viaje.ESTADO_TERMINADO,
            Viaje.ESTADO_CANCELADO,
            Viaje.ESTADO_NO_REALIZADO,
        ):
            with self.subTest(estado=estado_invalido):
                Viaje.objects.filter(pk=self.viaje.id).update(
                    estado=estado_invalido
                )
                with self.assertRaises(ValidationError) as ctx_estado:
                    servicios_viaje.reservar_cupo(
                        self.viaje.id, self.pasajero1
                    )
                self.assertIn(
                    'Solo se pueden solicitar cupos en viajes programados.',
                    ctx_estado.exception.messages,
                )

    def test_aceptar_solicitud_reserva_camino_feliz_y_errores(self) -> None:
        """Verifica aceptacion, alerta, permisos y errores de validacion."""
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero1)

        with self.assertRaises(ValidationError) as ctx_no_viaje:
            servicios_viaje.aceptar_solicitud_reserva(
                999999, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_no_viaje.exception.messages,
        )

        with self.assertRaises(PermissionDenied) as ctx_permiso:
            servicios_viaje.aceptar_solicitud_reserva(
                self.viaje.id, self.otro_conductor, self.pasajero1.id
            )
        self.assertEqual(
            str(ctx_permiso.exception),
            'Solo el conductor del viaje puede aceptar solicitudes.',
        )

        with self.assertRaises(ValidationError) as ctx_sin_pendiente:
            servicios_viaje.aceptar_solicitud_reserva(
                self.viaje.id, self.conductor, self.pasajero2.id
            )
        self.assertIn(
            'No se encontró una solicitud pendiente para este pasajero.',
            ctx_sin_pendiente.exception.messages,
        )

        reserva = servicios_viaje.aceptar_solicitud_reserva(
            self.viaje.id, self.conductor, self.pasajero1.id
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.RESERVADO)

        alerta = Alerta.objects.filter(
            usuario=self.pasajero1,
            viaje=self.viaje,
            tipo='reserva_aceptada',
        ).first()
        self.assertIsNotNone(alerta)
        assert alerta is not None
        self.assertEqual(alerta.titulo, '¡Solicitud aceptada!')
        self.assertEqual(
            alerta.enlace_accion,
            reverse('seguimiento_pasajero', args=[self.viaje.id]),
        )

        # Segunda llamada falla porque ya no esta en PENDIENTE
        with self.assertRaises(ValidationError) as ctx_doble:
            servicios_viaje.aceptar_solicitud_reserva(
                self.viaje.id, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'No se encontró una solicitud pendiente para este pasajero.',
            ctx_doble.exception.messages,
        )

        # Falla si el viaje no esta en estado programado
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        with self.assertRaises(ValidationError) as ctx_estado:
            servicios_viaje.aceptar_solicitud_reserva(
                self.viaje.id, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'Solo se pueden gestionar solicitudes en viajes programados.',
            ctx_estado.exception.messages,
        )
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )

    def test_rechazar_solicitud_reserva_camino_feliz_y_errores(self) -> None:
        """Verifica rechazo, restitucion de cupo, alerta y errores."""
        servicios_viaje.reservar_cupo(self.viaje.id, self.pasajero1)

        with self.assertRaises(ValidationError) as ctx_no_viaje:
            servicios_viaje.rechazar_solicitud_reserva(
                999999, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_no_viaje.exception.messages,
        )

        with self.assertRaises(PermissionDenied) as ctx_permiso:
            servicios_viaje.rechazar_solicitud_reserva(
                self.viaje.id, self.otro_conductor, self.pasajero1.id
            )
        self.assertEqual(
            str(ctx_permiso.exception),
            'Solo el conductor del viaje puede rechazar solicitudes.',
        )

        with self.assertRaises(ValidationError) as ctx_sin_pendiente:
            servicios_viaje.rechazar_solicitud_reserva(
                self.viaje.id, self.conductor, self.pasajero2.id
            )
        self.assertIn(
            'No se encontró una solicitud pendiente para este pasajero.',
            ctx_sin_pendiente.exception.messages,
        )

        reserva = servicios_viaje.rechazar_solicitud_reserva(
            self.viaje.id,
            self.conductor,
            self.pasajero1.id,
            motivo='Ruta modificada',
        )
        self.assertEqual(reserva.estado, ReservaViaje.Estado.RECHAZADO)
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.cupos, 2)

        alerta = Alerta.objects.filter(
            usuario=self.pasajero1,
            viaje=self.viaje,
            tipo='reserva_rechazada',
        ).first()
        self.assertIsNotNone(alerta)
        assert alerta is not None
        self.assertEqual(alerta.titulo, 'Solicitud de viaje no aceptada')
        self.assertEqual(alerta.enlace_accion, '')

        # Falla si el viaje no esta en estado programado
        crear_reserva(
            self.viaje,
            self.pasajero2,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        with self.assertRaises(ValidationError) as ctx_estado:
            servicios_viaje.rechazar_solicitud_reserva(
                self.viaje.id, self.conductor, self.pasajero2.id
            )
        self.assertIn(
            'Solo se pueden gestionar solicitudes en viajes programados.',
            ctx_estado.exception.messages,
        )
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )

    def test_iniciar_partir_y_terminar_viaje_idempotencia_y_errores(
        self,
    ) -> None:
        """Verifica ciclo programado->iniciado->en_viaje->terminado."""
        crear_reserva(
            self.viaje,
            self.pasajero1,
            estado=ReservaViaje.Estado.RESERVADO,
        )

        # Errores de viaje inexistente y permisos
        for funcion, mensaje_permiso in (
            (
                servicios_viaje.iniciar_viaje,
                'Solo el conductor del viaje puede iniciarlo.',
            ),
            (
                servicios_viaje.partir_en_viaje,
                'Solo el conductor del viaje puede actualizar su salida.',
            ),
            (
                servicios_viaje.terminar_viaje,
                'Solo el conductor del viaje puede finalizarlo.',
            ),
        ):
            with self.subTest(funcion=funcion.__name__):
                with self.assertRaises(ValidationError) as ctx_id:
                    funcion(999999, self.conductor)
                self.assertIn(
                    'El viaje solicitado no existe.',
                    ctx_id.exception.messages,
                )
                with self.assertRaises(PermissionDenied) as ctx_perm:
                    funcion(self.viaje.id, self.otro_conductor)
                self.assertEqual(str(ctx_perm.exception), mensaje_permiso)

        # No se puede partir ni terminar desde programado
        with self.assertRaises(ValidationError):
            servicios_viaje.partir_en_viaje(self.viaje.id, self.conductor)
        with self.assertRaises(ValidationError):
            servicios_viaje.terminar_viaje(self.viaje.id, self.conductor)

        # 1. Iniciar viaje e idempotencia
        viaje_iniciado = servicios_viaje.iniciar_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_iniciado.estado, Viaje.ESTADO_INICIADO)
        self.assertIsNotNone(viaje_iniciado.iniciado_en)
        eventos_inicio = RegistroEventoViaje.objects.filter(
            viaje=self.viaje, tipo_evento=RegistroEventoViaje.EVENTO_INICIO
        ).count()
        self.assertEqual(eventos_inicio, 1)

        viaje_iniciado_2 = servicios_viaje.iniciar_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_iniciado_2.estado, Viaje.ESTADO_INICIADO)
        self.assertEqual(
            RegistroEventoViaje.objects.filter(
                viaje=self.viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ).count(),
            1,
        )

        # 2. Partir en viaje e idempotencia
        viaje_en_ruta = servicios_viaje.partir_en_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_en_ruta.estado, Viaje.ESTADO_EN_VIAJE)
        self.assertIsNotNone(viaje_en_ruta.en_viaje_en)
        self.assertEqual(
            RegistroEventoViaje.objects.filter(
                viaje=self.viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ).count(),
            2,
        )

        viaje_en_ruta_2 = servicios_viaje.partir_en_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_en_ruta_2.estado, Viaje.ESTADO_EN_VIAJE)
        self.assertEqual(
            RegistroEventoViaje.objects.filter(
                viaje=self.viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_INICIO,
            ).count(),
            2,
        )

        # 3. Terminar viaje e idempotencia
        viaje_terminado = servicios_viaje.terminar_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_terminado.estado, Viaje.ESTADO_TERMINADO)
        self.assertFalse(viaje_terminado.activo)
        self.assertIsNotNone(viaje_terminado.terminado_en)
        self.assertEqual(
            RegistroEventoViaje.objects.filter(
                viaje=self.viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
            ).count(),
            1,
        )

        viaje_terminado_2 = servicios_viaje.terminar_viaje(
            self.viaje.id, self.conductor
        )
        self.assertEqual(viaje_terminado_2.estado, Viaje.ESTADO_TERMINADO)
        self.assertEqual(
            RegistroEventoViaje.objects.filter(
                viaje=self.viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_TERMINO,
            ).count(),
            1,
        )

    def test_cancelar_reserva_pasajero_penalizaciones_y_errores(self) -> None:
        """Verifica penalizacion segun estado del viaje y validaciones."""
        with self.assertRaises(ValidationError) as ctx_no_viaje:
            servicios_viaje.cancelar_reserva_pasajero(999999, self.pasajero1)
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_no_viaje.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_sin_reserva:
            servicios_viaje.cancelar_reserva_pasajero(
                self.viaje.id, self.pasajero1
            )
        self.assertIn(
            'No tienes una reserva o solicitud activa en este viaje.',
            ctx_sin_reserva.exception.messages,
        )

        # Reserva confirmada en viaje programado -> sin penalizacion
        reserva_prog = crear_reserva(
            self.viaje,
            self.pasajero1,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        _, penalizado_prog = servicios_viaje.cancelar_reserva_pasajero(
            self.viaje.id, self.pasajero1
        )
        self.assertFalse(penalizado_prog)
        reserva_prog.refresh_from_db()
        self.assertEqual(reserva_prog.estado, ReservaViaje.Estado.CANCELADO)

        # Reserva confirmada en viaje iniciado -> CON penalizacion
        # El mismo pasajero1 vuelve a reservar tras la cancelacion previa
        reserva_ini = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero1
        )
        self.assertEqual(
            ReservaViaje.objects.filter(
                viaje=self.viaje, pasajero=self.pasajero1
            ).count(),
            1,
        )
        reserva_ini.estado = ReservaViaje.Estado.RESERVADO
        reserva_ini.save()
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        _, penalizado_ini = servicios_viaje.cancelar_reserva_pasajero(
            self.viaje.id, self.pasajero1, motivo='Imprevisto'
        )
        self.assertTrue(penalizado_ini)
        reserva_ini.refresh_from_db()
        self.assertEqual(reserva_ini.estado, ReservaViaje.Estado.CANCELADO)
        historial = HistorialCancelacionViaje.objects.filter(
            viaje=self.viaje,
            actor=self.pasajero1,
            penalizacion_aplicada=True,
        ).first()
        self.assertIsNotNone(historial)

        # Solicitud PENDIENTE en viaje iniciado -> SIN penalizacion
        crear_reserva(
            self.viaje,
            self.pasajero2,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        _, penalizado_pend = servicios_viaje.cancelar_reserva_pasajero(
            self.viaje.id, self.pasajero2
        )
        self.assertFalse(penalizado_pend)

        # Viaje ya terminado o cancelado impide cancelar reserva activa
        pasajero_fin = crear_usuario('pasajero_cancela_fin')
        crear_reserva(
            self.viaje,
            pasajero_fin,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_TERMINADO
        )
        with self.assertRaises(ValidationError) as ctx_fin:
            servicios_viaje.cancelar_reserva_pasajero(
                self.viaje.id, pasajero_fin
            )
        self.assertIn(
            'No se puede cancelar una reserva en un viaje ya '
            'finalizado o cancelado.',
            ctx_fin.exception.messages,
        )

    def test_cancelar_viaje_conductor_penalizacion_alertas_y_errores(
        self,
    ) -> None:
        """Verifica cancelacion por conductor, alertas urgentes y errores."""
        with self.assertRaises(ValidationError) as ctx_no_viaje:
            servicios_viaje.cancelar_viaje_conductor(999999, self.conductor)
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_no_viaje.exception.messages,
        )

        with self.assertRaises(PermissionDenied) as ctx_permiso:
            servicios_viaje.cancelar_viaje_conductor(
                self.viaje.id, self.otro_conductor
            )
        self.assertEqual(
            str(ctx_permiso.exception),
            'Solo el conductor puede cancelar este viaje.',
        )

        # Crear pasajeros afectados (uno pendiente, uno reservado)
        r_pendiente = crear_reserva(
            self.viaje,
            self.pasajero1,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        r_reservado = crear_reserva(
            self.viaje,
            self.pasajero2,
            estado=ReservaViaje.Estado.RESERVADO,
        )

        # Si el viaje esta iniciado, cancelar aplica penalizacion
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        viaje_canc, penalizado = servicios_viaje.cancelar_viaje_conductor(
            self.viaje.id,
            self.conductor,
            motivo='Falla mecanica',
            detalles='Bateria descargada',
        )
        self.assertTrue(penalizado)
        self.assertEqual(viaje_canc.estado, Viaje.ESTADO_CANCELADO)
        self.assertFalse(viaje_canc.activo)
        self.assertEqual(viaje_canc.motivo_cancelacion, 'Falla mecanica')

        # Las reservas activas deben haber pasado a estado CANCELADO (Fase 3)
        r_pendiente.refresh_from_db()
        r_reservado.refresh_from_db()
        self.assertEqual(r_pendiente.estado, ReservaViaje.Estado.CANCELADO)
        self.assertEqual(r_reservado.estado, ReservaViaje.Estado.CANCELADO)

        alertas_urgentes = Alerta.objects.filter(
            viaje=self.viaje,
            tipo='viaje_cancelado',
            prioridad='urgente',
        )
        self.assertEqual(alertas_urgentes.count(), 2)

        # Intentar cancelar por segunda vez lanza ValidationError
        with self.assertRaises(ValidationError) as ctx_doble:
            servicios_viaje.cancelar_viaje_conductor(
                self.viaje.id, self.conductor
            )
        self.assertIn(
            'El viaje ya se encuentra terminado o cancelado.',
            ctx_doble.exception.messages,
        )

    def test_tiempo_anticipacion_cancelacion_minutos_hu20(self) -> None:
        """Verifica el calculo de minutos de anticipacion (HU20 / EX-02)."""
        ahora = timezone.now()
        zona = timezone.get_current_timezone()
        salida_futura = ahora + timedelta(hours=2, minutes=30)
        salida_local = salida_futura.astimezone(zona)

        viaje_futuro = Viaje.objects.create(
            origen='Campus Concepcion',
            destino='Chiguayante',
            fecha=salida_local.date(),
            hora=salida_local.time(),
            cupos=3,
            conductor=self.conductor,
            estado=Viaje.ESTADO_PROGRAMADO,
        )
        crear_reserva(
            viaje_futuro,
            self.pasajero1,
            estado=ReservaViaje.Estado.RESERVADO,
        )

        servicios_viaje.cancelar_reserva_pasajero(
            viaje_futuro.id, self.pasajero1, motivo='Cambio de planes'
        )
        historial_pasajero = HistorialCancelacionViaje.objects.filter(
            viaje=viaje_futuro, actor=self.pasajero1
        ).first()
        self.assertIsNotNone(historial_pasajero)
        self.assertGreaterEqual(
            historial_pasajero.tiempo_anticipacion_minutos, 149
        )
        self.assertLessEqual(
            historial_pasajero.tiempo_anticipacion_minutos, 151
        )

        servicios_viaje.cancelar_viaje_conductor(
            viaje_futuro.id, self.conductor, motivo='Emergencia'
        )
        historial_conductor = HistorialCancelacionViaje.objects.filter(
            viaje=viaje_futuro, actor=self.conductor
        ).first()
        self.assertIsNotNone(historial_conductor)
        self.assertGreaterEqual(
            historial_conductor.tiempo_anticipacion_minutos, 149
        )

        # Viaje en curso o pasado guarda 0 minutos
        viaje_iniciado = Viaje.objects.create(
            origen='Campus Concepcion',
            destino='San Pedro',
            fecha=salida_local.date(),
            hora=salida_local.time(),
            cupos=2,
            conductor=self.conductor,
            estado=Viaje.ESTADO_INICIADO,
        )
        crear_reserva(
            viaje_iniciado,
            self.pasajero2,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        servicios_viaje.cancelar_reserva_pasajero(
            viaje_iniciado.id, self.pasajero2
        )
        hist_ini = HistorialCancelacionViaje.objects.filter(
            viaje=viaje_iniciado, actor=self.pasajero2
        ).first()
        self.assertIsNotNone(hist_ini)
        self.assertEqual(hist_ini.tiempo_anticipacion_minutos, 0)

    def test_marcar_descendido_y_confirmar_llegada_errores_y_alertas(
        self,
    ) -> None:
        """Cubre validaciones de marcar_pasajero_descendido y confirmar."""
        with self.assertRaises(ValidationError) as ctx_no_viaje:
            servicios_viaje.marcar_pasajero_descendido(
                999999, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'El viaje solicitado no existe.',
            ctx_no_viaje.exception.messages,
        )

        with self.assertRaises(PermissionDenied) as ctx_permiso:
            servicios_viaje.marcar_pasajero_descendido(
                self.viaje.id, self.otro_conductor, self.pasajero1.id
            )
        self.assertEqual(
            str(ctx_permiso.exception),
            'Solo el conductor del viaje puede registrar '
            'bajadas de pasajeros.',
        )

        with self.assertRaises(ValidationError) as ctx_sin_res:
            servicios_viaje.marcar_pasajero_descendido(
                self.viaje.id, self.conductor, self.pasajero1.id
            )
        self.assertIn(
            'No se encontró una reserva activa para este pasajero '
            'en este viaje.',
            ctx_sin_res.exception.messages,
        )

        with self.assertRaises(ValidationError) as ctx_conf_sin_res:
            servicios_viaje.confirmar_llegada_pasajero(
                self.viaje.id, self.pasajero1
            )
        self.assertIn(
            'No tienes ninguna reserva registrada en este viaje.',
            ctx_conf_sin_res.exception.messages,
        )

        # Si la reserva esta en PENDIENTE, no puede confirmar llegada
        reserva = crear_reserva(
            self.viaje,
            self.pasajero1,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        with self.assertRaises(ValidationError) as ctx_conf_inactiva:
            servicios_viaje.confirmar_llegada_pasajero(
                self.viaje.id, self.pasajero1
            )
        self.assertIn(
            'No puedes confirmar la llegada si la reserva no está activa.',
            ctx_conf_inactiva.exception.messages,
        )

        # Pasar a RESERVADO, marcar descenso y confirmar llegada
        reserva.estado = ReservaViaje.Estado.RESERVADO
        reserva.save()
        servicios_viaje.marcar_pasajero_descendido(
            self.viaje.id, self.conductor, self.pasajero1.id
        )
        alerta_bajada = Alerta.objects.filter(
            usuario=self.pasajero1,
            viaje=self.viaje,
            tipo='pasajero_descendido',
        ).first()
        self.assertIsNotNone(alerta_bajada)
        assert alerta_bajada is not None
        self.assertEqual(alerta_bajada.titulo, '¿Llegaste a tu destino?')

        servicios_viaje.confirmar_llegada_pasajero(
            self.viaje.id, self.pasajero1
        )
        alerta_conf = Alerta.objects.filter(
            usuario=self.conductor,
            viaje=self.viaje,
            tipo='llegada_confirmada',
        ).first()
        self.assertIsNotNone(alerta_conf)
        assert alerta_conf is not None
        self.assertEqual(alerta_conf.titulo, 'Llegada Confirmada')


@unittest.skipUnless(
    connection.vendor == 'mysql',
    'La prueba de concurrencia con select_for_update requiere MySQL.',
)
class PruebasConcurrenciaReservas(TransactionTestCase):
    """Verifica bloqueo select_for_update con hilos concurrentes en MySQL."""

    def test_dos_pasajeros_reservan_en_paralelo_el_ultimo_cupo(self) -> None:
        """Exactamente uno tiene exito y los cupos nunca quedan negativos."""
        conductor = crear_conductor(username='conductor_concurrencia')
        pasajero_a = crear_usuario(username='pasajero_conc_a')
        pasajero_b = crear_usuario(username='pasajero_conc_b')
        viaje = crear_viaje(conductor=conductor, cupos=1)

        barrera = threading.Barrier(2)
        exitos: list[int] = []
        errores: list[Exception] = []
        candado = threading.Lock()

        def intentar_reserva(pasajero: object) -> None:
            try:
                barrera.wait(timeout=5)
                reserva = servicios_viaje.reservar_cupo(
                    viaje.id, pasajero  # type: ignore[arg-type]
                )
                with candado:
                    exitos.append(reserva.id)
            except Exception as exc:  # noqa: BLE001
                with candado:
                    errores.append(exc)
            finally:
                connections.close_all()

        hilo_a = threading.Thread(
            target=intentar_reserva, args=(pasajero_a,)
        )
        hilo_b = threading.Thread(
            target=intentar_reserva, args=(pasajero_b,)
        )
        hilo_a.start()
        hilo_b.start()
        hilo_a.join(timeout=10)
        hilo_b.join(timeout=10)

        self.assertEqual(len(exitos), 1)
        self.assertEqual(len(errores), 1)
        self.assertIsInstance(errores[0], ValidationError)

        viaje.refresh_from_db()
        self.assertEqual(viaje.cupos, 0)
        self.assertGreaterEqual(viaje.cupos, 0)
        self.assertEqual(
            ReservaViaje.objects.filter(viaje=viaje).count(),
            1,
        )
