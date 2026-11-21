"""Pruebas de caracterizacion para vistas de cuentas y gestion (2.2)."""
from unittest.mock import patch

from django.contrib.auth.hashers import check_password
from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .. import views
from ..models import (
    Alerta,
    HistorialCancelacionViaje,
    RegistroEventoViaje,
    ReservaViaje,
    TokenUsuario,
    Usuario,
    Viaje,
)
from .utilidades import (
    CABECERA_AJAX,
    CLAVE_PRUEBA_POR_DEFECTO,
    crear_conductor,
    crear_reserva,
    crear_usuario,
    crear_viaje,
    iniciar_sesion_cliente,
)


class PruebasVistasCuentasYGestionViajes(TestCase):
    """Caracteriza registro, sesion, tokens, edicion y eliminacion."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Configura usuarios y un viaje base para las pruebas."""
        cls.conductor = crear_conductor(
            username='conductor_cuentas',
            nombre_completo='Conductor Cuentas',
            email='conductor_cuentas@inacapmail.cl',
            sede='Concepción-Talcahuano',
        )
        cls.pasajero = crear_usuario(
            username='pasajero_cuentas',
            nombre_completo='Pasajero Cuentas',
            email='pasajero_cuentas@inacapmail.cl',
            sede='Concepción-Talcahuano',
        )

    def setUp(self) -> None:
        """Limpia el estado de la cache antes de cada prueba unitaria."""
        super().setUp()
        cache.clear()

    def test_inicio_de_sesion_get_y_ramas_post(self) -> None:
        """Caracteriza InicioDeSesion: enumeracion de usuarios y estados."""
        url = reverse('login')
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertIn('sedes', resp_get.context)
        self.assertIn('carreras', resp_get.context)

        # 1. Falta usuario o contrasena -> 400
        resp_vacio = self.client.post(
            url, {'username': '', 'password': '', 'tipo_usuario': 'Pasajero'}
        )
        self.assertEqual(resp_vacio.status_code, 400)
        self.assertEqual(
            resp_vacio.json(),
            {
                'success': False,
                'message': 'Debes ingresar usuario y contraseña.',
            },
        )

        # 2. tipo_usuario invalido -> 400
        # Normalizacion con .strip().lower() (D3/C1): valor invalido -> 400
        resp_tipo = self.client.post(
            url,
            {
                'username': self.pasajero.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
                'tipo_usuario': 'Invalido',
            },
        )
        self.assertEqual(resp_tipo.status_code, 400)
        self.assertEqual(
            resp_tipo.json(),
            {
                'success': False,
                'message': (
                    'Selecciona si ingresarás como pasajero o conductor.'
                ),
            },
        )

        # 3. Usuario no registrado -> 401
        # Mitigacion de enumeracion de usuarios (D1/C3): mensaje unificado
        resp_no_existe = self.client.post(
            url,
            {
                'username': 'no_existe_xyz',
                'password': CLAVE_PRUEBA_POR_DEFECTO,
                'tipo_usuario': 'Pasajero',
            },
        )
        self.assertEqual(resp_no_existe.status_code, 401)
        self.assertEqual(
            resp_no_existe.json(),
            {
                'success': False,
                'message': 'Usuario o contraseña incorrectos.',
            },
        )

        # 4. Usuario inactivo -> 403
        inactivo = crear_usuario(
            username='inactivo_login', is_active=False
        )
        resp_inactivo = self.client.post(
            url,
            {
                'username': inactivo.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
                'tipo_usuario': 'Pasajero',
            },
        )
        self.assertEqual(resp_inactivo.status_code, 403)
        self.assertEqual(
            resp_inactivo.json(),
            {
                'success': False,
                'message': (
                    'Debes verificar tu correo institucional antes de '
                    'iniciar sesión.'
                ),
            },
        )

        # 5. Contrasena incorrecta -> 401
        # Mitigacion de enumeracion de usuarios (D1/C3): mensaje unificado
        resp_bad_pass = self.client.post(
            url,
            {
                'username': self.pasajero.username,
                'password': 'clave-equivocada',
                'tipo_usuario': 'Pasajero',
            },
        )
        self.assertEqual(resp_bad_pass.status_code, 401)
        self.assertEqual(
            resp_bad_pass.json(),
            {
                'success': False,
                'message': 'Usuario o contraseña incorrectos.',
            },
        )

        # 6. Login exitoso -> 200
        resp_ok = self.client.post(
            url,
            {
                'username': self.pasajero.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
                'tipo_usuario': 'Conductor',
            },
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(
            resp_ok.json(),
            {'success': True, 'tipo_usuario': 'Conductor'},
        )

    def test_registrar_viaje_validaciones_exito_y_entrada_hostil(
        self,
    ) -> None:
        """Verifica RegistrarViaje con cupos y hora validadas (D7/C4)."""
        url = reverse('registrar_viaje')
        iniciar_sesion_cliente(self.client, self.conductor)


        # Cupos fuera de rango (<0 o >8) devuelve 400 con error en contexto
        for cupo_invalido in ('0', '9'):
            with self.subTest(cupo=cupo_invalido):
                resp_rango = self.client.post(
                    url,
                    {
                        'origen': 'Estacionamiento',
                        'destino': 'Centro',
                        'hora': '09:00',
                        'cupos': cupo_invalido,
                    },
                )
                self.assertEqual(resp_rango.status_code, 400)
                self.assertEqual(
                    resp_rango.context['error'],
                    'El número de cupos debe estar entre 0 y 8.',
                )

        # Entrada hostil: cupos no numerico devuelve 400 controlado (C4)
        resp_hostil = self.client.post(
            url,
            {
                'origen': 'Estacionamiento',
                'destino': 'Centro',
                'hora': '09:00',
                'cupos': 'no_numerico',
            },
        )
        self.assertEqual(resp_hostil.status_code, 400)
        self.assertEqual(
            resp_hostil.context['error'],
            'El número de cupos debe estar entre 0 y 8.',
        )

        # Hora invalida devuelve 400 con mensaje de validar_hora_viaje (C5)
        resp_hora = self.client.post(
            url,
            {
                'origen': 'Estacionamiento',
                'destino': 'Centro',
                'hora': 'hora_invalida',
                'cupos': '3',
            },
        )
        self.assertEqual(resp_hora.status_code, 400)
        self.assertEqual(
            resp_hora.context['error'],
            'La hora del viaje no es válida.',
        )

        # Fallo de base de datos (IntegrityError) devuelve 200 con error
        with patch.object(
            Viaje.objects,
            'create',
            side_effect=IntegrityError('Error BD simulado'),
        ):
            resp_bd = self.client.post(
                url,
                {
                    'origen': 'Estacionamiento',
                    'destino': 'Centro',
                    'hora': '09:00',
                    'cupos': '3',
                },
            )
            self.assertEqual(resp_bd.status_code, 200)
            self.assertEqual(
                resp_bd.context['error'],
                'Error al registrar el viaje',
            )

    def test_modificar_viaje_get_post_y_comportamiento_actual(self) -> None:
        """Verifica modificar_viaje con bloqueo, estados y cupos (D7)."""
        viaje = crear_viaje(
            conductor=self.conductor,
            origen='Origen A',
            destino='Destino A',
            cupos=3,
        )
        url = reverse('modificar_viaje', args=[viaje.id])

        # Otro usuario obtiene 404 porque filtra por conductor=request.user
        iniciar_sesion_cliente(self.client, self.pasajero)
        resp_ajeno = self.client.get(url)
        self.assertEqual(resp_ajeno.status_code, 404)

        # GET del conductor propietario
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(resp_get.context['viaje'], viaje)
        self.assertIn('estacionamientos', resp_get.context)

        # Viaje iniciado: GET y POST devuelven 400 (D7)
        Viaje.objects.filter(pk=viaje.id).update(estado=Viaje.ESTADO_INICIADO)
        resp_get_iniciado = self.client.get(url)
        self.assertEqual(resp_get_iniciado.status_code, 400)
        self.assertIn('estacionamientos', resp_get_iniciado.context)
        self.assertIn(
            'Solo se pueden modificar viajes en estado programado.',
            resp_get_iniciado.context['error'],
        )

        resp_post_iniciado = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '3',
            },
        )
        self.assertEqual(resp_post_iniciado.status_code, 400)
        self.assertIn(
            'Solo se pueden modificar viajes en estado programado.',
            resp_post_iniciado.context['error'],
        )

        # Restaurar a programado para pruebas de validaciones
        Viaje.objects.filter(pk=viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )

        # Hora invalida devuelve 400
        resp_hora_bad = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': 'hora_invalida',
                'cupos': '3',
            },
        )
        self.assertEqual(resp_hora_bad.status_code, 400)
        self.assertEqual(
            resp_hora_bad.context['error'],
            'La hora del viaje no es válida.',
        )

        # Cupos invalidos (> 8) devuelve 400
        resp_cupos_bad = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '99',
            },
        )
        self.assertEqual(resp_cupos_bad.status_code, 400)
        self.assertEqual(
            resp_cupos_bad.context['error'],
            'El número de cupos debe estar entre 0 y 8.',
        )

        # Cupos negativos devuelve 400
        resp_cupos_neg = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '-1',
            },
        )
        self.assertEqual(resp_cupos_neg.status_code, 400)

        # Con reservas activas: cupos=0 es valido si total 1..8
        crear_reserva(
            viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        resp_cupo_cero = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '0',
            },
        )
        self.assertEqual(resp_cupo_cero.status_code, 302)
        viaje.refresh_from_db()
        self.assertEqual(viaje.cupos, 0)

        # Con 1 reserva activa, cupos=8 da capacidad total 9 (> 8) -> 400
        resp_cupo_exceso = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '8',
            },
        )
        self.assertEqual(resp_cupo_exceso.status_code, 400)
        self.assertEqual(
            resp_cupo_exceso.context['error'],
            'El número de cupos debe estar entre 0 y 8.',
        )

        # Modificacion exitosa con datos validos
        resp_post = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '3',
            },
        )
        self.assertEqual(resp_post.status_code, 302)
        self.assertEqual(resp_post.url, reverse('destinos_conductor'))
        viaje.refresh_from_db()
        self.assertEqual(viaje.origen, 'Origen Modificado')
        self.assertEqual(viaje.destino, 'Destino Modificado')
        self.assertEqual(viaje.cupos, 3)
        self.assertTrue(
            RegistroEventoViaje.objects.filter(
                viaje=viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_MODIFICACION,
            ).exists()
        )

    def test_modificar_viaje_bloqueo_concurrente_select_for_update(
        self,
    ) -> None:
        """Verifica que modificar_viaje bloquee la fila (D7)."""
        viaje = crear_viaje(
            conductor=self.conductor,
            origen='Origen A',
            destino='Destino A',
            cupos=3,
        )
        url = reverse('modificar_viaje', args=[viaje.id])
        iniciar_sesion_cliente(self.client, self.conductor)

        with patch(
            'viajes.vistas.Viaje.objects.select_for_update',
            wraps=Viaje.objects.select_for_update,
        ) as mock_sfu:
            resp = self.client.post(
                url,
                {
                    'origen': 'Origen B',
                    'destino': 'Destino B',
                    'hora': '12:00',
                    'cupos': '2',
                },
            )
            self.assertEqual(resp.status_code, 302)
            mock_sfu.assert_called_once()

    def test_registrar_usuario_validaciones_correo_y_exito(self) -> None:
        """Caracteriza RegistrarUsuario (normal y AJAX) y mail.outbox."""
        url = reverse('registrar_usuario')
        datos_base = {
            'username': 'nuevo_estudiante',
            'nombre_completo': 'Nuevo Estudiante',
            'email': 'nuevo_estudiante@inacapmail.cl',
            'carrera': 'Informatica',
            'sede': 'Concepción-Talcahuano',
            'password': 'Password123!',
            'password2': 'Password123!',
        }

        # 1. Correo no termina en @inacapmail.cl
        # Validacion estricta de dominio institucional (D4): mensaje explicito
        datos_mal_dominio = {**datos_base, 'email': 'alumno@inacap.cl'}
        resp_dom_ajax = self.client.post(
            url, datos_mal_dominio, **CABECERA_AJAX
        )
        self.assertEqual(resp_dom_ajax.status_code, 200)
        self.assertEqual(
            resp_dom_ajax.json(),
            {
                'success': False,
                'message': (
                    'El correo electrónico debe terminar en @inacapmail.cl'
                ),
            },
        )
        resp_dom_norm = self.client.post(url, datos_mal_dominio)
        self.assertEqual(resp_dom_norm.status_code, 200)
        self.assertEqual(
            resp_dom_norm.context['error'],
            'El correo electrónico debe terminar en @inacapmail.cl',
        )

        # 2. Correo ya registrado
        datos_email_dup = {**datos_base, 'email': self.pasajero.email}
        resp_email_dup = self.client.post(
            url, datos_email_dup, **CABECERA_AJAX
        )
        self.assertEqual(
            resp_email_dup.json(),
            {
                'success': False,
                'message': 'El correo electrónico ya está registrado',
            },
        )

        # 3. Contrasenas no coinciden
        datos_pass = {**datos_base, 'password2': 'OtraClave123!'}
        resp_pass = self.client.post(url, datos_pass, **CABECERA_AJAX)
        self.assertEqual(
            resp_pass.json(),
            {'success': False, 'message': 'Las contraseñas no coinciden'},
        )

        # 4. Username ya registrado
        datos_user_dup = {**datos_base, 'username': self.pasajero.username}
        resp_user_dup = self.client.post(
            url, datos_user_dup, **CABECERA_AJAX
        )
        self.assertEqual(
            resp_user_dup.json(),
            {
                'success': False,
                'message': 'El nombre de usuario ya está registrado',
            },
        )

        # 5. Error al enviar correo revierte transaccion (500 AJAX / 200 HTML)
        with patch(
            'cuentas.tokens.enviar_correo_institucional',
            side_effect=RuntimeError('Fallo SMTP'),
        ):
            resp_err_ajax = self.client.post(
                url, datos_base, **CABECERA_AJAX
            )
            self.assertEqual(resp_err_ajax.status_code, 500)
            self.assertEqual(
                resp_err_ajax.json(),
                {
                    'success': False,
                    'message': (
                        'No fue posible completar el registro. '
                        'Inténtalo nuevamente.'
                    ),
                },
            )
            resp_err_norm = self.client.post(url, datos_base)
            self.assertEqual(resp_err_norm.status_code, 200)
            self.assertEqual(
                resp_err_norm.context['error'],
                'No fue posible completar el registro. Inténtalo nuevamente.',
            )
            self.assertFalse(
                Usuario.objects.filter(username='nuevo_estudiante').exists()
            )

        # 6. Registro exitoso normal (redirige a VistaInicioDeSesion y envia)
        mail.outbox.clear()
        resp_ok_norm = self.client.post(url, datos_base)
        self.assertEqual(resp_ok_norm.status_code, 302)
        self.assertEqual(resp_ok_norm.url, reverse('iniciar_sesion'))
        usuario_creado = Usuario.objects.get(username='nuevo_estudiante')
        self.assertFalse(usuario_creado.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'Activa tu cuenta de InRuta')

    def test_activar_cuenta_por_get_y_metodos(self) -> None:
        """Verifica activar_cuenta: GET confirma y POST activa (D5/C6)."""
        usuario_inactivo = crear_usuario(
            username='por_activar', is_active=False
        )
        token_plano = views.generar_token_seguro(
            usuario_inactivo, TokenUsuario.TIPO_ACTIVACION, 60
        )
        url = reverse('activar_cuenta', args=[token_plano])

        # 1. Metodo no permitido (PUT) devuelve 405
        resp_put = self.client.put(url)
        self.assertEqual(resp_put.status_code, 405)
        self.assertEqual(
            resp_put.json(),
            {'success': False, 'message': 'Método no permitido'},
        )

        # 2. GET con token valido renderiza confirmacion sin activar (D5)
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertTemplateUsed(resp_get, 'cuentas/confirmar_activacion.html')
        self.assertEqual(resp_get.context['token'], token_plano)
        usuario_inactivo.refresh_from_db()
        self.assertFalse(usuario_inactivo.is_active)

        # 3. POST con token valido activa la cuenta y redirige con mensaje
        resp_post = self.client.post(url, follow=True)
        self.assertEqual(resp_post.status_code, 200)
        self.assertRedirects(resp_post, reverse('iniciar_sesion'))
        mensajes = [m.message for m in resp_post.context['messages']]
        self.assertIn(
            'Cuenta activada correctamente. Ya puedes iniciar sesión.',
            mensajes,
        )
        usuario_inactivo.refresh_from_db()
        self.assertTrue(usuario_inactivo.is_active)

        # 4. Reutilizar el mismo token devuelve 400
        resp_reuso = self.client.get(url)
        self.assertEqual(resp_reuso.status_code, 400)
        self.assertEqual(
            resp_reuso.json(),
            {
                'success': False,
                'message': (
                    'El enlace de activación no es válido o ya expiró.'
                ),
            },
        )

    def test_solicitar_recuperacion_cambiar_y_restablecer_contrasena(
        self,
    ) -> None:
        """Caracteriza recuperacion, CambiarContraseña y Restablecer."""
        url_solicitar = reverse('solicitar_recuperacion')
        mail.outbox.clear()

        # Correo no registrado responde igual (sin enviar correo)
        resp_no_reg = self.client.post(
            url_solicitar, {'email': 'fantasma@inacapmail.cl'}
        )
        self.assertEqual(resp_no_reg.status_code, 200)
        self.assertEqual(
            resp_no_reg.json(),
            {
                'success': True,
                'message': (
                    'Si el correo está registrado, recibirás un enlace '
                    'para continuar.'
                ),
            },
        )
        self.assertEqual(len(mail.outbox), 0)

        # Correo registrado activo envia correo con token
        resp_reg = self.client.post(
            url_solicitar, {'email': self.pasajero.email}
        )
        self.assertEqual(resp_reg.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].subject, 'Recupera tu contraseña de InRuta'
        )

        # CambiarContraseña por GET da 405; por POST envia correo
        iniciar_sesion_cliente(self.client, self.pasajero)
        url_cambiar = reverse('cambiar_contrasena')
        self.assertEqual(self.client.get(url_cambiar).status_code, 405)

        mail.outbox.clear()
        resp_cambiar = self.client.post(url_cambiar)
        self.assertEqual(resp_cambiar.status_code, 200)
        self.assertEqual(
            resp_cambiar.json(),
            {
                'success': True,
                'message': (
                    'Revisa tu correo institucional para autorizar el cambio.'
                ),
            },
        )
        self.assertEqual(len(mail.outbox), 1)

        # Error al enviar correo en CambiarContraseña devuelve 500
        with patch(
            'cuentas.tokens.enviar_correo_institucional',
            side_effect=RuntimeError('Error correo'),
        ):
            resp_err_cambio = self.client.post(url_cambiar)
            self.assertEqual(resp_err_cambio.status_code, 500)
            self.assertEqual(
                resp_err_cambio.json(),
                {
                    'success': False,
                    'message': (
                        'No fue posible enviar el correo de autorización.'
                    ),
                },
            )

        # RestablecerContraseña con token invalido, valido, mismatch, debil, ok
        url_invalido = reverse(
            'restablecer_contrasena', args=['token-inexistente']
        )
        resp_inv = self.client.get(url_invalido)
        self.assertEqual(resp_inv.status_code, 400)
        self.assertEqual(
            resp_inv.json(),
            {
                'success': False,
                'message': (
                    'El enlace de recuperación no es válido o ya expiró.'
                ),
            },
        )

        token_rec = views.generar_token_seguro(
            self.pasajero, TokenUsuario.TIPO_RECUPERACION, 30
        )
        url_rec = reverse('restablecer_contrasena', args=[token_rec])

        # Metodo PUT no permitido -> 405
        resp_put = self.client.put(url_rec)
        self.assertEqual(resp_put.status_code, 405)

        # Contrasenas no coinciden
        resp_mismatch = self.client.post(
            url_rec,
            {
                'password_nueva': 'NuevaClaveSegura123!',
                'confirmar_password': 'OtraClave123!',
            },
        )
        self.assertEqual(resp_mismatch.status_code, 200)
        self.assertEqual(
            resp_mismatch.json(),
            {'success': False, 'message': 'Las contraseñas no coinciden'},
        )

        # Contrasena debil (muy corta)
        resp_debil = self.client.post(
            url_rec,
            {'password_nueva': '123', 'confirmar_password': '123'},
        )
        self.assertEqual(resp_debil.status_code, 200)
        self.assertFalse(resp_debil.json()['success'])

        # Exito al restablecer contrasena
        nueva_clave = 'NuevaClaveSegura2026!'
        resp_reset_ok = self.client.post(
            url_rec,
            {
                'password_nueva': nueva_clave,
                'confirmar_password': nueva_clave,
            },
        )
        self.assertEqual(resp_reset_ok.status_code, 200)
        self.assertEqual(
            resp_reset_ok.json(),
            {
                'success': True,
                'message': 'Contraseña actualizada correctamente.',
            },
        )
        self.pasajero.refresh_from_db()
        self.assertTrue(self.pasajero.check_password(nueva_clave))

    def test_editar_usuario_conductor_y_pasajero_y_colision_username(
        self,
    ) -> None:
        """Verifica edicion de perfiles, GET con usuario y 400 por colision."""
        iniciar_sesion_cliente(self.client, self.conductor)
        url_cond = reverse('editar_conductor')

        # GET renderiza plantilla con usuario en contexto (D8)
        resp_get_cond = self.client.get(url_cond)
        self.assertEqual(resp_get_cond.status_code, 200)
        self.assertEqual(resp_get_cond.context['usuario'], self.conductor)

        resp_cond = self.client.post(
            url_cond,
            {
                'username': 'conductor_renombrado',
                'carrera': 'Mecanica Automotriz',
                'sede': 'Temuco',
                'patente': 'ZZZZ99',
                'vehiculo': 'Camioneta Roja',
                'telefono': '+56999998888',
            },
        )
        self.assertEqual(resp_cond.status_code, 302)
        self.assertEqual(resp_cond.url, reverse('perfil_conductor'))
        self.conductor.refresh_from_db()
        self.assertEqual(self.conductor.username, 'conductor_renombrado')
        self.assertEqual(self.conductor.patente, 'ZZZZ99')

        iniciar_sesion_cliente(self.client, self.pasajero)
        url_pas = reverse('editar_pasajero')

        # GET renderiza plantilla de pasajero con usuario en contexto
        resp_get_pas = self.client.get(url_pas)
        self.assertEqual(resp_get_pas.status_code, 200)
        self.assertEqual(resp_get_pas.context['usuario'], self.pasajero)

        resp_pas = self.client.post(
            url_pas,
            {
                'username': 'pasajero_renombrado',
                'carrera': 'Administracion',
                'sede': 'Chillán',
                'telefono': '+56977776666',
            },
        )
        self.assertEqual(resp_pas.status_code, 302)
        self.assertEqual(resp_pas.url, reverse('perfil_pasajero'))
        self.pasajero.refresh_from_db()
        self.assertEqual(self.pasajero.username, 'pasajero_renombrado')

        # Entrada con username duplicado: valida unicidad con 400 (D8)
        resp_dup = self.client.post(
            url_pas,
            {
                'username': 'conductor_renombrado',
                'carrera': 'Carrera No Aplicada',
            },
        )
        self.assertEqual(resp_dup.status_code, 400)
        self.assertEqual(
            resp_dup.context['error'],
            'El nombre de usuario ya está registrado',
        )
        # Verifica que la instancia en contexto este recargada limpia de BD
        self.assertEqual(
            resp_dup.context['usuario'].carrera, 'Administracion'
        )
        self.pasajero.refresh_from_db()
        self.assertEqual(self.pasajero.username, 'pasajero_renombrado')

    def test_eliminar_cuenta_cascada_y_falta_de_campo_password(self) -> None:
        """Verifica anonimizacion (D6/C7), validacion de password y viajes."""
        conductor_borrar = crear_conductor(
            username='conductor_a_borrar',
            sede='Concepción-Talcahuano',
        )
        pasajero_afectado = crear_usuario(username='pasajero_afectado_casc')
        viaje = crear_viaje(conductor=conductor_borrar)
        reserva = crear_reserva(
            viaje, pasajero_afectado, estado=ReservaViaje.Estado.RESERVADO
        )
        alerta_propia = Alerta.objects.create(
            usuario=conductor_borrar,
            titulo='Alerta propia',
            mensaje='Mensaje',
            tipo='sistema',
        )
        alerta_viaje = Alerta.objects.create(
            usuario=pasajero_afectado,
            viaje=viaje,
            titulo='Alerta del viaje',
            mensaje='Mensaje',
            tipo='viaje_iniciado',
        )
        historial_canc = HistorialCancelacionViaje.objects.create(
            viaje=viaje,
            actor=pasajero_afectado,
            motivo='Cancelacion previa',
            estado_anterior=Viaje.ESTADO_PROGRAMADO,
        )
        evento = RegistroEventoViaje.objects.create(
            viaje=viaje,
            usuario_actor=conductor_borrar,
            usuario_afectado=pasajero_afectado,
            tipo_evento=RegistroEventoViaje.EVENTO_CREACION,
        )

        url = reverse('eliminar_cuenta')
        iniciar_sesion_cliente(self.client, conductor_borrar)

        # 1. GET devuelve 405
        self.assertEqual(self.client.get(url).status_code, 405)

        # 2. Falta de campo 'password' devuelve 400 (D6)
        resp_sin_pass = self.client.post(url, {})
        self.assertEqual(resp_sin_pass.status_code, 400)
        self.assertEqual(
            resp_sin_pass.json(),
            {
                'success': False,
                'message': (
                    'Debes ingresar tu contraseña para eliminar la cuenta.'
                ),
            },
        )

        # 3. Contrasena incorrecta devuelve 200 con success=False
        resp_wrong = self.client.post(url, {'password': 'clave-falsa'})
        self.assertEqual(resp_wrong.status_code, 200)
        self.assertEqual(
            resp_wrong.json(),
            {'success': False, 'message': 'Contraseña incorrecta'},
        )

        # 4. Bloqueo si tiene viajes activos como conductor (D6/C7)
        resp_bloq = self.client.post(
            url, {'password': CLAVE_PRUEBA_POR_DEFECTO}
        )
        self.assertEqual(resp_bloq.status_code, 200)
        self.assertFalse(resp_bloq.json()['success'])
        self.assertIn(
            'viajes activos o programados',
            resp_bloq.json()['message'],
        )

        # 5. Sin viajes activos: cancela viaje para permitir eliminacion
        viaje.estado = Viaje.ESTADO_CANCELADO
        viaje.save()
        reserva.estado = ReservaViaje.Estado.CANCELADO
        reserva.save()

        resp_ok = self.client.post(
            url, {'password': CLAVE_PRUEBA_POR_DEFECTO}
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(
            resp_ok.json(),
            {'success': True, 'message': 'Cuenta eliminada exitosamente'},
        )

        # 6. La fila NO se borra; se anonimiza y desactiva preservando sede
        conductor_borrar.refresh_from_db()
        self.assertTrue(
            Usuario.objects.filter(pk=conductor_borrar.pk).exists()
        )
        self.assertFalse(conductor_borrar.is_active)
        self.assertEqual(
            conductor_borrar.username, f'eliminado_{conductor_borrar.id}'
        )
        self.assertEqual(
            conductor_borrar.email,
            f'eliminado_{conductor_borrar.id}@eliminado.invalid',
        )
        self.assertEqual(conductor_borrar.first_name, '')
        self.assertEqual(conductor_borrar.last_name, '')
        self.assertEqual(conductor_borrar.nombre_completo, '')
        self.assertEqual(conductor_borrar.carrera, '')
        self.assertEqual(conductor_borrar.telefono, '')
        self.assertEqual(conductor_borrar.vehiculo, '')
        self.assertEqual(conductor_borrar.patente, '')
        self.assertEqual(conductor_borrar.sede, 'Concepción-Talcahuano')
        self.assertFalse(conductor_borrar.has_usable_password())

        # 7. No hay borrado en cascada de viajes, reservas ni alertas
        self.assertTrue(Viaje.objects.filter(pk=viaje.pk).exists())
        self.assertTrue(ReservaViaje.objects.filter(pk=reserva.pk).exists())
        self.assertTrue(
            HistorialCancelacionViaje.objects.filter(
                pk=historial_canc.pk
            ).exists()
        )
        self.assertTrue(Alerta.objects.filter(pk=alerta_propia.pk).exists())
        self.assertTrue(Alerta.objects.filter(pk=alerta_viaje.pk).exists())
        evento.refresh_from_db()
        self.assertEqual(evento.viaje, viaje)
        self.assertEqual(evento.usuario_actor, conductor_borrar)
        self.assertEqual(evento.usuario_afectado, pasajero_afectado)


class PruebasSeguridadAutenticacionFase1(TestCase):
    """Verifica limites de tasa, proxies, timing attacks y normalizacion."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Crea usuario activo de prueba."""
        cls.pasajero = crear_usuario(
            username='pasajero_seguridad_m7',
            nombre_completo='Pasajero Seguridad M7',
            email='pasajero_seguridad_m7@inacapmail.cl',
            sede='Concepción-Talcahuano',
        )

    def setUp(self) -> None:
        """Limpia la cache antes de cada prueba para aislar contadores."""
        super().setUp()
        cache.clear()

    def test_obtener_ip_cliente_resolucion_y_sanitizacion(self) -> None:
        """Verifica la extraccion de IP segun NUMERO_PROXIES_CONFIABLES."""
        rf = RequestFactory()

        # N = 0: siempre usa REMOTE_ADDR
        with override_settings(NUMERO_PROXIES_CONFIABLES=0):
            req0 = rf.get(
                '/',
                REMOTE_ADDR='192.168.1.100',
                HTTP_X_FORWARDED_FOR='203.0.113.195, 198.51.100.1',
            )
            self.assertEqual(views.obtener_ip_cliente(req0), '192.168.1.100')

        # N = 1: toma la primera desde la derecha (Azure)
        with override_settings(NUMERO_PROXIES_CONFIABLES=1):
            req1 = rf.get(
                '/',
                REMOTE_ADDR='10.0.0.1',
                HTTP_X_FORWARDED_FOR='203.0.113.195, 198.51.100.1',
            )
            self.assertEqual(views.obtener_ip_cliente(req1), '198.51.100.1')

        # N = 2: toma la segunda desde la derecha
        with override_settings(NUMERO_PROXIES_CONFIABLES=2):
            req2 = rf.get(
                '/',
                REMOTE_ADDR='10.0.0.1',
                HTTP_X_FORWARDED_FOR='203.0.113.195, 198.51.100.1, 10.0.0.2',
            )
            self.assertEqual(views.obtener_ip_cliente(req2), '198.51.100.1')

        # Sanitizacion de puertos e IPv6
        with override_settings(NUMERO_PROXIES_CONFIABLES=0):
            req_puerto = rf.get('/', REMOTE_ADDR='192.168.1.50:8080')
            self.assertEqual(
                views.obtener_ip_cliente(req_puerto), '192.168.1.50'
            )

            req_ipv6_puerto = rf.get('/', REMOTE_ADDR='[2001:db8::1]:8080')
            self.assertEqual(
                views.obtener_ip_cliente(req_ipv6_puerto), '2001:db8::1'
            )

            req_ipv6_corchetes = rf.get('/', REMOTE_ADDR='[2001:db8::2]')
            self.assertEqual(
                views.obtener_ip_cliente(req_ipv6_corchetes), '2001:db8::2'
            )

            req_ipv6_plana = rf.get('/', REMOTE_ADDR='2001:db8::3')
            self.assertEqual(
                views.obtener_ip_cliente(req_ipv6_plana), '2001:db8::3'
            )

        # Faltan entradas en X-Forwarded-For -> recurre a REMOTE_ADDR
        with override_settings(NUMERO_PROXIES_CONFIABLES=3):
            req_insuficiente = rf.get(
                '/',
                REMOTE_ADDR='127.0.0.1',
                HTTP_X_FORWARDED_FOR='198.51.100.1',
            )
            self.assertEqual(
                views.obtener_ip_cliente(req_insuficiente), '127.0.0.1'
            )

    def test_timing_attacks_mitigacion_hash_ficticio(self) -> None:
        """Verifica que check_password use HASH_FICTICIO si no hay usuario."""
        url = reverse('login')
        with patch(
            'cuentas.vistas.check_password', wraps=check_password
        ) as mock_check:
            resp = self.client.post(
                url,
                {
                    'username': 'usuario_totalmente_inexistente',
                    'password': 'clave_arbitraria',
                    'tipo_usuario': 'Pasajero',
                },
            )
            self.assertEqual(resp.status_code, 401)
            self.assertEqual(
                resp.json()['message'],
                'Usuario o contraseña incorrectos.',
            )
            mock_check.assert_called_with(
                'clave_arbitraria', views.HASH_FICTICIO
            )

    def test_limite_tasa_inicio_sesion_usuario_e_ip(self) -> None:
        """Verifica 429 al superar 5 intentos por usuario o 30 por IP."""
        url = reverse('login')

        # 5 intentos fallidos para el mismo usuario
        for i in range(5):
            resp = self.client.post(
                url,
                {
                    'username': self.pasajero.username,
                    'password': 'clave-incorrecta',
                    'tipo_usuario': 'Pasajero',
                },
                REMOTE_ADDR=f'192.168.10.{i}',
            )
            self.assertEqual(resp.status_code, 401)

        # 6to intento para el mismo usuario -> 429
        resp_bloqueado = self.client.post(
            url,
            {
                'username': self.pasajero.username,
                'password': 'clave-incorrecta',
                'tipo_usuario': 'Pasajero',
            },
            REMOTE_ADDR='192.168.10.99',
        )
        self.assertEqual(resp_bloqueado.status_code, 429)
        self.assertFalse(resp_bloqueado.json()['success'])
        self.assertEqual(
            resp_bloqueado.json()['message'],
            'Has superado el límite de intentos. '
            'Tu cuenta está bloqueada temporalmente por 15 minutos.',
        )

        cache.clear()

        # 30 intentos fallidos desde la misma IP con usuarios distintos
        ip_fija = '198.51.100.55'
        for i in range(30):
            resp = self.client.post(
                url,
                {
                    'username': f'usuario_distinto_{i}',
                    'password': 'clave-incorrecta',
                    'tipo_usuario': 'Pasajero',
                },
                REMOTE_ADDR=ip_fija,
            )
            self.assertEqual(resp.status_code, 401)

        # 31ro intento desde la misma IP -> 429
        resp_ip_bloqueada = self.client.post(
            url,
            {
                'username': 'otro_usuario_mas',
                'password': 'clave-incorrecta',
                'tipo_usuario': 'Pasajero',
            },
            REMOTE_ADDR=ip_fija,
        )
        self.assertEqual(resp_ip_bloqueada.status_code, 429)

    def test_limite_tasa_admin_login(self) -> None:
        """Verifica 429 al superar intentos fallidos en login admin."""
        url = reverse('administracion_iniciar_sesion')

        for _ in range(5):
            resp = self.client.post(
                url,
                {
                    'username': 'admin_objetivo',
                    'password': 'clave-invalida',
                },
            )
            self.assertEqual(resp.status_code, 200)

        # 6to intento -> 429 renderizando plantilla
        resp_bloqueado = self.client.post(
            url,
            {
                'username': 'admin_objetivo',
                'password': 'clave-invalida',
            },
        )
        self.assertEqual(resp_bloqueado.status_code, 429)
        self.assertIn('error', resp_bloqueado.context)
        nombres_plantillas = [t.name for t in resp_bloqueado.templates]
        self.assertIn('admin_login.html', nombres_plantillas)

    def test_limite_tasa_solicitar_recuperacion(self) -> None:
        """Verifica que solicitar_recuperacion cuente cada intento (C9)."""
        url = reverse('solicitar_recuperacion')

        for _ in range(5):
            resp = self.client.post(
                url,
                {'email': 'prueba_limite@inacapmail.cl'},
            )
            self.assertEqual(resp.status_code, 200)

        # 6ta solicitud con el mismo correo -> 429
        resp_bloqueado = self.client.post(
            url,
            {'email': 'prueba_limite@inacapmail.cl'},
        )
        self.assertEqual(resp_bloqueado.status_code, 429)
        self.assertFalse(resp_bloqueado.json()['success'])

    def test_tipo_usuario_tolerancia_espacios_y_capitalizacion(self) -> None:
        """Verifica normalizacion .strip().lower() preservando respuesta."""
        url = reverse('login')
        casos = [
            ('conductor', 'Conductor'),
            (' Conductor ', 'Conductor'),
            ('CONDUCTOR', 'Conductor'),
            ('pasajero', 'Pasajero'),
            (' Pasajero ', 'Pasajero'),
            ('PASAJERO', 'Pasajero'),
        ]
        for entrada, esperada in casos:
            with self.subTest(entrada=entrada):
                resp = self.client.post(
                    url,
                    {
                        'username': self.pasajero.username,
                        'password': CLAVE_PRUEBA_POR_DEFECTO,
                        'tipo_usuario': entrada,
                    },
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.json()['tipo_usuario'], esperada)

    def test_inactividad_solo_tras_contrasena_correcta(self) -> None:
        """Comprueba inactividad (403) solo si la contrasena es correcta."""
        url = reverse('login')
        inactivo = crear_usuario(
            username='usuario_inactivo_d1',
            is_active=False,
        )

        # Contrasena incorrecta -> 401 unificado (no 403)
        resp_bad = self.client.post(
            url,
            {
                'username': inactivo.username,
                'password': 'clave-erronea',
                'tipo_usuario': 'Pasajero',
            },
        )
        self.assertEqual(resp_bad.status_code, 401)
        self.assertEqual(
            resp_bad.json()['message'],
            'Usuario o contraseña incorrectos.',
        )

        # Contrasena correcta -> 403 inactivo
        resp_ok = self.client.post(
            url,
            {
                'username': inactivo.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
                'tipo_usuario': 'Pasajero',
            },
        )
        self.assertEqual(resp_ok.status_code, 403)
        self.assertEqual(
            resp_ok.json()['message'],
            (
                'Debes verificar tu correo institucional antes de '
                'iniciar sesión.'
            ),
        )

    def test_registro_auditoria_logs_sin_texto_recibido(self) -> None:
        """Verifica que los logs incluyan usuario_existe sin texto recibido."""
        url = reverse('login')
        texto_sensible = 'usuario_sensible_xyz'

        with self.assertLogs('usuarios', level='WARNING') as cm:
            self.client.post(
                url,
                {
                    'username': texto_sensible,
                    'password': 'clave-invalida',
                    'tipo_usuario': 'Pasajero',
                },
            )
            salida = '\n'.join(cm.output)
            self.assertIn('usuario_existe=False', salida)
            self.assertNotIn(texto_sensible, salida)

        with self.assertLogs('usuarios', level='WARNING') as cm:
            self.client.post(
                url,
                {
                    'username': self.pasajero.username,
                    'password': 'clave-invalida',
                    'tipo_usuario': 'Pasajero',
                },
            )
            salida = '\n'.join(cm.output)
            self.assertIn('usuario_existe=True', salida)
            self.assertNotIn(self.pasajero.username, salida)


class PruebasSeguridadCuentasFase2(TestCase):
    """Pruebas de seguridad para Fase 2: activacion, perfil y eliminacion."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Crea conductor y pasajero base para las pruebas de fase 2."""
        cls.conductor = crear_conductor(
            username='conductor_seg_f2',
            nombre_completo='Conductor Seguridad F2',
            email='conductor_seg_f2@inacapmail.cl',
            sede='Santiago Sur',
        )
        cls.pasajero = crear_usuario(
            username='pasajero_seg_f2',
            nombre_completo='Pasajero Seguridad F2',
            email='pasajero_seg_f2@inacapmail.cl',
            sede='Santiago Sur',
            telefono='+56911112222',
        )

    def test_eliminar_cuenta_bloqueo_por_reservas_activas_pasajero(
        self,
    ) -> None:
        """Rechaza eliminar si el pasajero tiene reservas activas (D6/C7)."""
        viaje = crear_viaje(conductor=self.conductor)
        crear_reserva(
            viaje, self.pasajero, estado=ReservaViaje.Estado.RESERVADO
        )
        iniciar_sesion_cliente(self.client, self.pasajero)
        url = reverse('eliminar_cuenta')

        resp = self.client.post(
            url, {'password': CLAVE_PRUEBA_POR_DEFECTO}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()['success'])
        self.assertIn(
            'reservas activas como pasajero',
            resp.json()['message'],
        )

        self.pasajero.refresh_from_db()
        self.assertTrue(self.pasajero.is_active)
        self.assertEqual(self.pasajero.username, 'pasajero_seg_f2')

    def test_editar_usuario_render_recarga_usuario_limpio_de_bd(self) -> None:
        """Verifica que el error 400 recargue usuario limpio de BD (D8)."""
        iniciar_sesion_cliente(self.client, self.pasajero)
        url = reverse('editar_pasajero')

        resp = self.client.post(
            url,
            {
                'username': self.conductor.username,
                'telefono': '+56999990000',
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.context['error'],
            'El nombre de usuario ya está registrado',
        )
        self.assertEqual(
            resp.context['usuario'].telefono,
            '+56911112222',
        )

    def test_activar_cuenta_get_no_activa_usuario(self) -> None:
        """Verifica que GET a activar_cuenta no active la cuenta (D5/C6)."""
        usuario_inactivo = crear_usuario(
            username='inactivo_f2', is_active=False
        )
        token = views.generar_token_seguro(
            usuario_inactivo, TokenUsuario.TIPO_ACTIVACION, 60
        )
        url = reverse('activar_cuenta', args=[token])

        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        usuario_inactivo.refresh_from_db()
        self.assertFalse(usuario_inactivo.is_active)

    def test_editar_usuario_validador_username_invalido(self) -> None:
        """Rechaza caracteres invalidos en username con 400 (D8)."""
        iniciar_sesion_cliente(self.client, self.pasajero)
        url = reverse('editar_pasajero')

        resp = self.client.post(
            url,
            {'username': 'nombre con espacios invalidos!'},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('error', resp.context)

    def test_editar_usuario_ajax_exitoso_y_error_retornan_json(self) -> None:
        """Verifica que peticiones AJAX a edicion retornen payload JSON."""
        iniciar_sesion_cliente(self.client, self.conductor)
        url = reverse('editar_conductor')

        resp_exito = self.client.post(
            url,
            {
                'username': 'conductor_ajax_nuevo',
                'patente': 'BBBB11',
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_exito.status_code, 200)
        datos_exito = resp_exito.json()
        self.assertTrue(datos_exito['success'])
        self.assertEqual(
            datos_exito['message'],
            'Perfil actualizado exitosamente',
        )

        resp_error = self.client.post(
            url,
            {'username': self.pasajero.username},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp_error.status_code, 400)
        datos_error = resp_error.json()
        self.assertFalse(datos_error['success'])
        self.assertEqual(
            datos_error['message'],
            'El nombre de usuario ya está registrado',
        )

    def test_contextos_inicio_sesion_y_registro_incluyen_error_none(
        self,
    ) -> None:
        """Verifica que el contexto de sesion/registro incluya error=None."""
        for ruta in ('iniciar_sesion', 'registro'):
            with self.subTest(ruta=ruta):
                resp = self.client.get(reverse(ruta))
                self.assertEqual(resp.status_code, 200)
                self.assertIn('error', resp.context)
                self.assertIsNone(resp.context['error'])

    def test_inicio_sesion_renderiza_solo_ultimo_mensaje_acumulado(
        self,
    ) -> None:
        """Verifica que solo se renderice el ultimo mensaje acumulado."""
        from django.contrib.messages.storage.base import Message
        from django.template.loader import render_to_string

        mensajes = [
            Message(20, 'Mensaje previo 1'),
            Message(30, 'Mensaje previo 2'),
            Message(25, 'Ultimo mensaje recibido'),
        ]
        html = render_to_string(
            'cuentas/inicio_sesion.html',
            {
                'messages': mensajes,
                'csrf_token': 'dummy_csrf',
                'error': None,
            },
        )
        self.assertNotIn('Mensaje previo 1', html)
        self.assertNotIn('Mensaje previo 2', html)
        self.assertIn('Ultimo mensaje recibido', html)
        self.assertIn('btn-close', html)
