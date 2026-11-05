from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ..models import Alerta, Viaje


class PruebasRendimientoConsultasA6(TestCase):
    """Pruebas de rendimiento, ausencia de N+1 y alertas en lote (A6)."""

    def setUp(self) -> None:
        """Configura usuario pasajero base para las pruebas de A6."""
        self.modelo_usuario = get_user_model()
        self.pasajero = self.modelo_usuario.objects.create_user(
            username='pasajero_a6',
            password='clave-segura-123',
            email='pasajero_a6@inacapmail.cl',
            nombre_completo='Pasajero Pruebas A6',
            carrera='Ingenieria en Informatica',
            sede='Concepción-Talcahuano',
        )

    def test_contexto_limpio_y_renderizado_conductor_home_pasajero(
        self,
    ) -> None:
        """Verifica contexto sin 'usuarios' y renderizado de conductor."""
        conductor = self.modelo_usuario.objects.create_user(
            username='conductor_ctx_a6',
            password='clave-segura-123',
            email='conductor_ctx_a6@inacapmail.cl',
            nombre_completo='Carlos Conductor A6',
            carrera='Analista Programador',
            sede='Concepción-Talcahuano',
            vehiculo='Sedan Azul',
        )
        Viaje.objects.create(
            origen='Estacionamiento Principal',
            destino='San Pedro de la Paz',
            hora='08:30',
            cupos=3,
            conductor=conductor,
        )

        self.client.login(
            username=self.pasajero.username,
            password='clave-segura-123',
        )
        respuesta = self.client.get(reverse('inicio_pasajero'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('usuarios', respuesta.context)

        contenido_html = respuesta.content.decode('utf-8')
        self.assertIn('Carlos Conductor A6', contenido_html)
        self.assertIn('Analista Programador', contenido_html)
        self.assertIn('Sedan Azul', contenido_html)

    def test_ausencia_n_mas_1_en_home_pasajero(self) -> None:
        """Comprueba igual numero de consultas SQL con 3 vs 12 viajes."""
        self.client.login(
            username=self.pasajero.username,
            password='clave-segura-123',
        )

        for indice in range(3):
            conductor = self.modelo_usuario.objects.create_user(
                username=f'conductor_n1_{indice}',
                password='clave-segura-123',
                email=f'conductor_n1_{indice}@inacapmail.cl',
                nombre_completo=f'Conductor Numero {indice}',
                carrera='Ingenieria',
                sede='Concepción-Talcahuano',
            )
            Viaje.objects.create(
                origen='Estacionamiento Principal',
                destino=f'Destino {indice}',
                hora='09:00',
                cupos=4,
                conductor=conductor,
            )

        with CaptureQueriesContext(connection) as consultas_3:
            respuesta_3 = self.client.get(reverse('inicio_pasajero'))
        self.assertEqual(respuesta_3.status_code, 200)

        for indice in range(3, 12):
            conductor = self.modelo_usuario.objects.create_user(
                username=f'conductor_n1_{indice}',
                password='clave-segura-123',
                email=f'conductor_n1_{indice}@inacapmail.cl',
                nombre_completo=f'Conductor Numero {indice}',
                carrera='Ingenieria',
                sede='Concepción-Talcahuano',
            )
            Viaje.objects.create(
                origen='Estacionamiento Principal',
                destino=f'Destino {indice}',
                hora='09:00',
                cupos=4,
                conductor=conductor,
            )

        with CaptureQueriesContext(connection) as consultas_12:
            respuesta_12 = self.client.get(reverse('inicio_pasajero'))
        self.assertEqual(respuesta_12.status_code, 200)

        self.assertEqual(len(consultas_3), len(consultas_12))

    def test_escalabilidad_y_exactitud_de_ver_alertas(self) -> None:
        """Verifica limite de 25, preservacion de no leidas y SQL constante."""
        self.client.login(
            username=self.pasajero.username,
            password='clave-segura-123',
        )
        ahora = timezone.now()
        alertas_creadas: list[Alerta] = []
        for indice in range(30):
            alerta = Alerta.objects.create(
                usuario=self.pasajero,
                titulo=f'Alerta {indice + 1}',
                mensaje=f'Mensaje de prueba {indice + 1}',
                tipo='sistema',
                leida=False,
            )
            marca_tiempo = ahora - timedelta(minutes=indice)
            Alerta.objects.filter(pk=alerta.pk).update(
                fecha_creacion=marca_tiempo
            )
            alerta.refresh_from_db()
            alertas_creadas.append(alerta)

        respuesta = self.client.get(reverse('ver_alertas'))
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()

        self.assertEqual(datos['no_leidas_count'], 30)
        self.assertEqual(len(datos['alertas']), 25)
        self.assertTrue(
            all(item['leida'] is False for item in datos['alertas'])
        )

        ids_25_recientes = [alerta.id for alerta in alertas_creadas[:25]]
        ids_5_antiguas = [alerta.id for alerta in alertas_creadas[25:]]
        self.assertEqual(
            Alerta.objects.filter(
                id__in=ids_25_recientes, leida=True
            ).count(),
            25,
        )
        self.assertEqual(
            Alerta.objects.filter(
                id__in=ids_5_antiguas, leida=False
            ).count(),
            5,
        )
        alerta_26 = Alerta.objects.get(pk=alertas_creadas[25].pk)
        self.assertFalse(alerta_26.leida)

        # Comprobar cantidad constante de consultas SQL: 5 vs 25 no leidas
        Alerta.objects.filter(usuario=self.pasajero).delete()
        for indice in range(5):
            Alerta.objects.create(
                usuario=self.pasajero,
                titulo=f'Lote5 {indice}',
                mensaje='Mensaje',
                tipo='sistema',
                leida=False,
            )
        with CaptureQueriesContext(connection) as consultas_5:
            respuesta_5 = self.client.get(reverse('ver_alertas'))
        self.assertEqual(respuesta_5.status_code, 200)

        Alerta.objects.filter(usuario=self.pasajero).delete()
        for indice in range(25):
            Alerta.objects.create(
                usuario=self.pasajero,
                titulo=f'Lote25 {indice}',
                mensaje='Mensaje',
                tipo='sistema',
                leida=False,
            )
        with CaptureQueriesContext(connection) as consultas_25:
            respuesta_25 = self.client.get(reverse('ver_alertas'))
        self.assertEqual(respuesta_25.status_code, 200)

        self.assertEqual(len(consultas_5), len(consultas_25))

    def test_segmentacion_alertas_por_sede_en_registrar_viaje(self) -> None:
        """Verifica alertas solo para usuarios activos de la misma sede."""
        conductor_sede = self.modelo_usuario.objects.create_user(
            username='conductor_sede_a6',
            password='clave-segura-123',
            email='conductor_sede_a6@inacapmail.cl',
            nombre_completo='Conductor Sede Concepcion',
            carrera='Ingenieria',
            sede='Concepción-Talcahuano',
            is_active=True,
        )
        usuario_misma_sede_inactivo = self.modelo_usuario.objects.create_user(
            username='inactivo_misma_sede_a6',
            password='clave-segura-123',
            email='inactivo_a6@inacapmail.cl',
            nombre_completo='Usuario Inactivo',
            carrera='Ingenieria',
            sede='Concepción-Talcahuano',
            is_active=False,
        )
        usuario_otra_sede_activo = self.modelo_usuario.objects.create_user(
            username='activo_otra_sede_a6',
            password='clave-segura-123',
            email='otrase_a6@inacapmail.cl',
            nombre_completo='Usuario Otra Sede',
            carrera='Ingenieria',
            sede='Temuco',
            is_active=True,
        )

        self.client.login(
            username=conductor_sede.username,
            password='clave-segura-123',
        )
        respuesta = self.client.post(
            reverse('registrar_viaje'),
            {
                'origen': 'Estacionamiento Principal',
                'destino': 'Hualpen',
                'hora': '10:30',
                'cupos': 4,
            },
        )
        self.assertEqual(respuesta.status_code, 302)

        self.assertEqual(
            Alerta.objects.filter(
                usuario=self.pasajero,
                tipo='nuevo_viaje',
            ).count(),
            1,
        )
        self.assertEqual(
            Alerta.objects.filter(
                usuario=usuario_misma_sede_inactivo,
                tipo='nuevo_viaje',
            ).count(),
            0,
        )
        self.assertEqual(
            Alerta.objects.filter(
                usuario=usuario_otra_sede_activo,
                tipo='nuevo_viaje',
            ).count(),
            0,
        )
        self.assertEqual(
            Alerta.objects.filter(
                usuario=conductor_sede,
                tipo='nuevo_viaje',
            ).count(),
            0,
        )

    def test_deduplicacion_alertas_registro_viajes_rapidos_mismo_bucket(
        self,
    ) -> None:
        """Evita duplicar alertas al registrar viajes seguidos en 5 minutos."""
        conductor = self.modelo_usuario.objects.create_user(
            username='conductor_dedup_test',
            password='clave-segura-123',
            email='conductor_dedup_test@inacapmail.cl',
            nombre_completo='Conductor Deduplicacion',
            carrera='Informatica',
            sede='Concepción-Talcahuano',
            is_active=True,
        )
        self.client.login(
            username=conductor.username,
            password='clave-segura-123',
        )

        datos_viaje = {
            'origen': 'Estacionamiento Principal',
            'destino': 'San Pedro',
            'hora': '11:00',
            'cupos': 3,
        }

        # Primer registro de viaje
        resp_1 = self.client.post(reverse('registrar_viaje'), datos_viaje)
        self.assertEqual(resp_1.status_code, 302)

        # Segundo registro inmediato con mismos parametros
        resp_2 = self.client.post(reverse('registrar_viaje'), datos_viaje)
        self.assertEqual(resp_2.status_code, 302)

        # Se crearon ambos viajes correctamente
        self.assertEqual(
            Viaje.objects.filter(conductor=conductor).count(), 2
        )

        # Pero el destinatario solo recibio 1 alerta (deduplicada)
        self.assertEqual(
            Alerta.objects.filter(
                usuario=self.pasajero,
                tipo='nuevo_viaje',
            ).count(),
            1,
        )
