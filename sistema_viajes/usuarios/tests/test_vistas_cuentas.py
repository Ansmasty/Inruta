"""Pruebas de caracterizacion para vistas de cuentas y gestion (2.2)."""
from unittest.mock import patch

from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase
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

    def test_inicio_de_sesion_get_y_ramas_post(self) -> None:
        """Caracteriza InicioDeSesion: enumeracion de usuarios y estados."""
        url = reverse('InicioDeSesion')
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
        # CARACTERIZACION: se modificará en M7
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
        # CARACTERIZACION: se modificará en M7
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
            {'success': False, 'message': 'El usuario no está registrado.'},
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
        # CARACTERIZACION: se modificará en M7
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
            {'success': False, 'message': 'La contraseña es incorrecta.'},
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
        """Caracteriza RegistrarViaje y el ValueError actual en cupos."""
        url = reverse('RegistrarViaje')
        iniciar_sesion_cliente(self.client, self.conductor)

        # Cupos fuera de rango (<1 o >8) devuelve 200 con error en contexto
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
                self.assertEqual(resp_rango.status_code, 200)
                self.assertEqual(
                    resp_rango.context['error'],
                    'El número de cupos debe estar entre 1 y 8',
                )

        # Entrada hostil: cupos no numerico lanza ValueError no capturado
        # COMPORTAMIENTO ACTUAL (posible defecto): RegistrarViaje ejecuta
        # int(cupos) sin bloque try/except ValueError ( produciria 500 ).
        # CARACTERIZACION: se modificará en M7
        self.client.raise_request_exception = False
        try:
            resp_hostil = self.client.post(
                url,
                {
                    'origen': 'Estacionamiento',
                    'destino': 'Centro',
                    'hora': '09:00',
                    'cupos': 'no_numerico',
                },
            )
            self.assertEqual(resp_hostil.status_code, 500)
        finally:
            self.client.raise_request_exception = True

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
        """Caracteriza modificar_viaje, incluyendo edicion sin full_clean."""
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

        # POST modifica viaje incluso si ya esta iniciado y con cupos=99
        # COMPORTAMIENTO ACTUAL (posible defecto): modificar_viaje no llama
        # a full_clean(), permite cupos > 8 y permite editar viajes iniciados.
        # CARACTERIZACION: se modificará en M7
        Viaje.objects.filter(pk=viaje.id).update(estado=Viaje.ESTADO_INICIADO)
        resp_post = self.client.post(
            url,
            {
                'origen': 'Origen Modificado',
                'destino': 'Destino Modificado',
                'hora': '11:15',
                'cupos': '99',
            },
        )
        self.assertEqual(resp_post.status_code, 302)
        self.assertEqual(resp_post.url, reverse('destinoConductor'))
        viaje.refresh_from_db()
        self.assertEqual(viaje.origen, 'Origen Modificado')
        self.assertEqual(viaje.destino, 'Destino Modificado')
        self.assertEqual(viaje.cupos, 99)
        self.assertTrue(
            RegistroEventoViaje.objects.filter(
                viaje=viaje,
                tipo_evento=RegistroEventoViaje.EVENTO_MODIFICACION,
            ).exists()
        )

    def test_registrar_usuario_validaciones_correo_y_exito(self) -> None:
        """Caracteriza RegistrarUsuario (normal y AJAX) y mail.outbox."""
        url = reverse('RegistrarUsuario')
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
        # COMPORTAMIENTO ACTUAL (posible defecto): valida @inacapmail.cl
        # pero el mensaje de error dice 'INACAP.cl'.
        # CARACTERIZACION: se modificará en M7
        datos_mal_dominio = {**datos_base, 'email': 'alumno@inacap.cl'}
        resp_dom_ajax = self.client.post(
            url, datos_mal_dominio, **CABECERA_AJAX
        )
        self.assertEqual(resp_dom_ajax.status_code, 200)
        self.assertEqual(
            resp_dom_ajax.json(),
            {
                'success': False,
                'message': 'El correo electrónico debe ser de INACAP.cl',
            },
        )
        resp_dom_norm = self.client.post(url, datos_mal_dominio)
        self.assertEqual(resp_dom_norm.status_code, 200)
        self.assertEqual(
            resp_dom_norm.context['error'],
            'El correo electrónico debe ser de INACAP.cl',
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
        with patch.object(
            views,
            'enviar_correo_institucional',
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
        self.assertEqual(resp_ok_norm.url, reverse('VistaInicioDeSesion'))
        usuario_creado = Usuario.objects.get(username='nuevo_estudiante')
        self.assertFalse(usuario_creado.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'Activa tu cuenta de InRuta')

    def test_activar_cuenta_por_get_y_metodos(self) -> None:
        """Caracteriza activar_cuenta: consume token por GET y rechaza POST."""
        usuario_inactivo = crear_usuario(
            username='por_activar', is_active=False
        )
        token_plano = views.generar_token_seguro(
            usuario_inactivo, TokenUsuario.TIPO_ACTIVACION, 60
        )
        url = reverse('activar_cuenta', args=[token_plano])

        # POST devuelve 405
        # CARACTERIZACION: se modificará en M7
        resp_post = self.client.post(url)
        self.assertEqual(resp_post.status_code, 405)
        self.assertEqual(
            resp_post.json(),
            {'success': False, 'message': 'Método no permitido'},
        )

        # GET con token valido activa la cuenta
        # COMPORTAMIENTO ACTUAL (posible defecto): activar_cuenta modifica
        # estado y consume el token mediante una peticion GET.
        # CARACTERIZACION: se modificará en M7
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(
            resp_get.json(),
            {
                'success': True,
                'message': (
                    'Cuenta activada correctamente. '
                    'Ya puedes iniciar sesión.'
                ),
            },
        )
        usuario_inactivo.refresh_from_db()
        self.assertTrue(usuario_inactivo.is_active)

        # Reutilizar el mismo token devuelve 400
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
        url_cambiar = reverse('CambiarContraseña')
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
        with patch.object(
            views,
            'enviar_correo_institucional',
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
        """Caracteriza edicion de perfiles y 500 por username repetido."""
        iniciar_sesion_cliente(self.client, self.conductor)
        url_cond = reverse('editar_usuario_conductor')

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
        self.assertEqual(resp_cond.url, reverse('perfilUsuarioConductor'))
        self.conductor.refresh_from_db()
        self.assertEqual(self.conductor.username, 'conductor_renombrado')
        self.assertEqual(self.conductor.patente, 'ZZZZ99')

        iniciar_sesion_cliente(self.client, self.pasajero)
        url_pas = reverse('editar_usuario_pasajero')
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
        self.assertEqual(resp_pas.url, reverse('perfilUsuarioPasajero'))
        self.pasajero.refresh_from_db()
        self.assertEqual(self.pasajero.username, 'pasajero_renombrado')

        # Entrada hostil: username duplicado produce IntegrityError (500)
        # COMPORTAMIENTO ACTUAL (posible defecto): editar_usuario_pasajero y
        # editar_usuario_conductor hacen user.save() sin validar unicidad de
        # username ni capturar IntegrityError, devolviendo error 500.
        # CARACTERIZACION: se modificará en M7
        self.client.raise_request_exception = False
        try:
            with transaction.atomic():
                resp_dup = self.client.post(
                    url_pas,
                    {'username': 'conductor_renombrado'},
                )
            self.assertEqual(resp_dup.status_code, 500)
        finally:
            self.client.raise_request_exception = True

    def test_eliminar_cuenta_cascada_y_falta_de_campo_password(self) -> None:
        """Documenta borrado en cascada y KeyError (500) sin campo password."""
        conductor_borrar = crear_conductor(username='conductor_a_borrar')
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

        url = reverse('EliminarCuenta')
        iniciar_sesion_cliente(self.client, conductor_borrar)

        # GET devuelve 405
        self.assertEqual(self.client.get(url).status_code, 405)

        # Entrada hostil: POST sin el campo 'password' lanza KeyError (500)
        # COMPORTAMIENTO ACTUAL (posible defecto): EliminarCuenta accede a
        # request.POST['password'] directamente, lanzando KeyError (500) si
        # no viene en la peticion.
        # CARACTERIZACION: se modificará en M7
        self.client.raise_request_exception = False
        try:
            resp_sin_pass = self.client.post(url, {})
            self.assertEqual(resp_sin_pass.status_code, 500)
        finally:
            self.client.raise_request_exception = True

        # Contrasena incorrecta devuelve 200 con success=False
        resp_wrong = self.client.post(url, {'password': 'clave-falsa'})
        self.assertEqual(resp_wrong.status_code, 200)
        self.assertEqual(
            resp_wrong.json(),
            {'success': False, 'message': 'Contraseña incorrecta'},
        )

        # Contrasena correcta elimina usuario y ejecuta CASCADE en BD:
        # - Se borran: Viaje del conductor, ReservaViaje de otros pasajeros
        #   en ese viaje, HistorialCancelacionViaje del viaje, Alerta propia
        #   y Alerta asociada al viaje.
        # - Se conserva con SET_NULL: RegistroEventoViaje (viaje=None y
        #   usuario_actor=None).
        # COMPORTAMIENTO ACTUAL (posible defecto): user.delete() borra en
        # cascada los viajes del conductor junto con reservas, alertas e
        # historial de cancelaciones de otros usuarios.
        # CARACTERIZACION: se modificará en M7
        resp_ok = self.client.post(
            url, {'password': CLAVE_PRUEBA_POR_DEFECTO}
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(
            resp_ok.json(),
            {'success': True, 'message': 'Cuenta eliminada exitosamente'},
        )
        self.assertFalse(
            Usuario.objects.filter(pk=conductor_borrar.pk).exists()
        )
        self.assertFalse(Viaje.objects.filter(pk=viaje.pk).exists())
        self.assertFalse(ReservaViaje.objects.filter(pk=reserva.pk).exists())
        self.assertFalse(
            HistorialCancelacionViaje.objects.filter(
                pk=historial_canc.pk
            ).exists()
        )
        self.assertFalse(
            Alerta.objects.filter(
                pk__in=[alerta_propia.pk, alerta_viaje.pk]
            ).exists()
        )
        evento.refresh_from_db()
        self.assertIsNone(evento.viaje)
        self.assertIsNone(evento.usuario_actor)
        self.assertEqual(
            evento.usuario_afectado,
            pasajero_afectado,
        )
