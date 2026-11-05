from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from ..validators import validar_nombre_completo


class PruebasBarraNavegacionAdministracion(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username='admin1',
            password='clave-segura-123',
            email='a@example.com',
            nombre_completo='Admin',
            carrera='-',
            sede='Concepcion',
            is_staff=True,
        )

    def test_navbar_enlaza_todas_las_vistas_admin(self):
        self.client.login(username='admin1', password='clave-segura-123')
        url_panel = reverse('administracion_panel')
        html = self.client.get(url_panel).content.decode()
        for nombre in (
            'administracion_panel',
            'administracion_previsualizar_reporte',
            'administracion_historial_exportaciones',
            'administracion_ranking',
        ):
            assert reverse(nombre) in html
        assert 'aria-current="page"' in html

    def test_navbar_no_aparece_sin_sesion_staff(self):
        url_login = reverse('administracion_iniciar_sesion')
        html = self.client.get(url_login).content.decode()
        assert 'admin-nav-list' not in html

    def test_logout_admin_redirige_al_login_admin(self):
        self.client.login(username='admin1', password='clave-segura-123')
        respuesta = self.client.post(reverse('administracion_cerrar_sesion'))
        assert respuesta.status_code == 302
        assert respuesta.url == reverse('administracion_iniciar_sesion')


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
            reverse('registrar_usuario'),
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
            reverse('registrar_usuario'),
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


class PruebasCerrarSesion(TestCase):
    """Pruebas del comportamiento de CerrarSesion por GET y POST (A8)."""

    def setUp(self) -> None:
        """Crea un usuario de prueba para verificar la sesion."""
        self.usuario = get_user_model().objects.create_user(
            username='usuario_sesion_a8',
            password='clave-segura-123',
            nombre_completo='Usuario Sesion A8',
            email='sesion_a8@inacapmail.cl',
            carrera='Ingenieria en Informatica',
            sede='Concepción-Talcahuano',
        )

    def test_post_autenticado_cierra_sesion_y_redirige(self) -> None:
        """POST a CerrarSesion cierra la sesion y redirige al inicio."""
        self.client.login(
            username=self.usuario.username,
            password='clave-segura-123',
        )
        respuesta = self.client.post(reverse('cerrar_sesion'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse('iniciar_sesion'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_get_autenticado_redirige_sin_cerrar_sesion(self) -> None:
        """GET a CerrarSesion redirige al inicio conservando la sesion."""
        self.client.login(
            username=self.usuario.username,
            password='clave-segura-123',
        )
        respuesta = self.client.get(reverse('cerrar_sesion'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse('iniciar_sesion'))
        self.assertEqual(
            self.client.session.get('_auth_user_id'),
            str(self.usuario.pk),
        )

    def test_get_anonimo_redirige_a_login(self) -> None:
        """GET anonimo a CerrarSesion redirige a la ruta de login."""
        respuesta = self.client.get(reverse('cerrar_sesion'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('iniciar_sesion'), respuesta.url)
        self.assertIn('next=', respuesta.url)
