from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from cuentas.models import TokenUsuario
from cuentas.tokens import generar_token_seguro
from viajes.models import Viaje


# Setup the test class
class PruebasRegistrarViaje(TestCase):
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
            sede='Main Campus',
        )
        # Log in the test user
        self.client.login(username='testuser', password='testpassword')

    def test_registrar_viaje_success(self):
        # Simulate a POST request with valid data
        response = self.client.post(
            reverse('registrar_viaje'),
            {
                'origen': 'Estacionamiento A',
                'destino': 'Edificio B',
                'hora': '08:00',
                'patente': 'ABC1234',
                'cupos': 4,
                'conductor_id': self.user.id,
            },
        )
        # Check the response
        assert response.status_code == 302  # Redirect status
        # Verify the Viaje object is created
        assert Viaje.objects.filter(conductor=self.user).exists()

    def test_registrar_viaje_missing_conductor_id(self):
        # Desconectar usuario para simular falta de conductor
        self.client.logout()
        response = self.client.post(
            reverse('registrar_viaje'),
            {
                'origen': 'Estacionamiento A',
                'destino': 'Edificio B',
                'hora': '08:00',
                'patente': 'ABC1234',
                'cupos': 4,
            },
        )
        # Debe redirigir al login o mostrar vista con error
        assert response.status_code in (200, 302)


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
        respuesta = self.client.get(reverse('destinos_conductor'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'input-activar-viaje')
        self.assertNotContains(
            respuesta,
            f'id="viaje-activo-{self.viaje.id}"',
        )


class PruebasRutasHumo(TestCase):
    """Pruebas de humo para rutas sin parametros y recuperacion (A8)."""

    def setUp(self) -> None:
        """Crea usuario regular y usuario administrador para pruebas."""
        modelo_usuario = get_user_model()
        self.usuario = modelo_usuario.objects.create_user(
            username='usuario_humo_a8',
            password='clave-segura-123',
            nombre_completo='Usuario Humo A8',
            email='humo_a8@inacapmail.cl',
            carrera='Ingenieria en Informatica',
            sede='Concepción-Talcahuano',
        )
        self.administrador = modelo_usuario.objects.create_user(
            username='admin_humo_a8',
            password='clave-segura-123',
            nombre_completo='Admin Humo A8',
            email='admin_a8@inacapmail.cl',
            carrera='Administracion',
            sede='Concepción-Talcahuano',
            is_staff=True,
        )

    def test_inicio_de_sesion_y_login_por_get_renderizan_plantilla(
        self,
    ) -> None:
        """GET a /InicioDeSesion/ y /login/ responden 200 con plantilla."""
        for nombre_ruta in ('iniciar_sesion', 'login'):
            with self.subTest(ruta=nombre_ruta):
                respuesta = self.client.get(reverse(nombre_ruta))
                self.assertEqual(respuesta.status_code, 200)
                self.assertTemplateUsed(
                    respuesta, 'cuentas/inicio_sesion.html'
                )

    def test_rutas_publicas_sin_parametros_no_responden_5xx(self) -> None:
        """Las rutas publicas responden 200 o redireccion/405 y nunca 5xx."""
        rutas_publicas_get = (
            'iniciar_sesion',
            'login',
            'registro',
            'registrar_usuario',
            'administracion_iniciar_sesion',
        )
        for nombre_ruta in rutas_publicas_get:
            with self.subTest(ruta=nombre_ruta):
                respuesta = self.client.get(reverse(nombre_ruta))
                self.assertLess(respuesta.status_code, 500)
                self.assertIn(respuesta.status_code, (200, 302))

        respuesta_recuperacion = self.client.get(
            reverse('solicitar_recuperacion')
        )
        self.assertLess(respuesta_recuperacion.status_code, 500)
        self.assertEqual(respuesta_recuperacion.status_code, 405)

    def test_rutas_protegidas_redirigen_anonimo_y_responden_200_autenticado(
        self,
    ) -> None:
        """Rutas con login_required redirigen anonimo y dan 200 autenticado."""
        rutas_protegidas = (
            'inicio_conductor',
            'inicio_pasajero',
            'perfil_conductor',
            'perfil_pasajero',
            'destinos_conductor',
            'historial_viajes',
            'ver_alertas',
            'contar_alertas_no_leidas',
            'registrar_viaje',
            'editar_conductor',
            'editar_pasajero',
        )
        for nombre_ruta in rutas_protegidas:
            with self.subTest(ruta=nombre_ruta, estado='anonimo'):
                respuesta_anon = self.client.get(reverse(nombre_ruta))
                self.assertEqual(respuesta_anon.status_code, 302)

        self.client.login(
            username=self.usuario.username,
            password='clave-segura-123',
        )
        for nombre_ruta in rutas_protegidas:
            with self.subTest(ruta=nombre_ruta, estado='autenticado'):
                respuesta_auth = self.client.get(reverse(nombre_ruta))
                self.assertEqual(respuesta_auth.status_code, 200)

    def test_rutas_solo_post_y_administracion_nunca_responden_5xx_en_get(
        self,
    ) -> None:
        """Rutas solo POST o de administracion nunca devuelven 5xx por GET."""
        rutas_adicionales = (
            'cambiar_contrasena',
            'eliminar_cuenta',
            'cerrar_sesion',
            'administracion_cerrar_sesion',
            'administracion_panel',
            'administracion_previsualizar_reporte',
            'administracion_exportar_reporte',
            'administracion_historial_exportaciones',
            'administracion_ranking',
            'administracion_asignar_recompensa',
        )
        for nombre_ruta in rutas_adicionales:
            with self.subTest(ruta=nombre_ruta, estado='anonimo'):
                respuesta = self.client.get(reverse(nombre_ruta))
                self.assertLess(respuesta.status_code, 500)

        self.client.login(
            username=self.administrador.username,
            password='clave-segura-123',
        )
        for nombre_ruta in rutas_adicionales:
            with self.subTest(ruta=nombre_ruta, estado='staff'):
                respuesta = self.client.get(reverse(nombre_ruta))
                self.assertLess(respuesta.status_code, 500)

    def test_restablecer_contrasena_con_token_valido_renderiza_plantilla(
        self,
    ) -> None:
        """GET a restablecer_contrasena con token valido responde 200."""
        token_plano = generar_token_seguro(
            self.usuario,
            TokenUsuario.TIPO_RECUPERACION,
            15,
        )
        respuesta = self.client.get(
            reverse('restablecer_contrasena', args=[token_plano])
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(
            respuesta,
            'cuentas/recuperacion_contrasena.html',
        )
