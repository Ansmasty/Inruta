"""Pruebas de caracterizacion para las 10 vistas de ciclo de vida (2.1)."""
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .. import servicios_viaje
from ..models import ReservaViaje, Viaje
from .utilidades import (
    CABECERA_AJAX,
    crear_conductor,
    crear_reserva,
    crear_usuario,
    crear_viaje,
    extraer_mensajes_respuesta,
    iniciar_sesion_cliente,
)


class PruebasVistasCicloVidaViaje(TestCase):
    """Congela codigos HTTP, JSON, messages y redirecciones de las 10 vistas.

    Criterio de deteccion AJAX en produccion:
    request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    (en django.test.Client se envia como HTTP_X_REQUESTED_WITH).
    """

    @classmethod
    def setUpTestData(cls) -> None:
        """Crea usuarios y un viaje base para las pruebas."""
        cls.conductor = crear_conductor(
            username='conductor_ciclo',
            nombre_completo='Conductor Ciclo',
        )
        cls.intruso = crear_usuario(
            username='intruso_ciclo',
            nombre_completo='Usuario Intruso',
        )
        cls.pasajero = crear_usuario(
            username='pasajero_ciclo',
            nombre_completo='Pasajero Ciclo',
        )
        cls.viaje = crear_viaje(
            conductor=cls.conductor,
            origen='Campus Concepcion',
            destino='Coronel',
            cupos=2,
        )

    def _verificar_get_y_post_anonimo(
        self, url: str
    ) -> None:
        """Verifica que anonimo redirige a login y GET autenticado da 400."""
        self.client.logout()
        resp_post_anon = self.client.post(url)
        self.assertEqual(resp_post_anon.status_code, 302)
        self.assertEqual(
            resp_post_anon.url,
            f"{reverse('iniciar_sesion')}?next={url}",
        )

        iniciar_sesion_cliente(self.client, self.conductor)
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 400)
        self.assertEqual(
            resp_get.content.decode('utf-8'),
            'Método no permitido.',
        )

    def test_vista_iniciar_viaje(self) -> None:
        """Caracteriza iniciar_viaje_view en todas sus ramas."""
        url = reverse('iniciar_viaje', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', 'Solo el conductor del viaje puede iniciarlo.')],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {
                'success': False,
                'message': 'Solo el conductor del viaje puede iniciarlo.',
            },
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('destinos_conductor'))
        mensaje_esperado = (
            'Viaje iniciado. Se ha notificado a tus pasajeros que estás '
            'en el punto de encuentro.'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_esperado)],
        )

        # Exito AJAX
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_esperado,
                'estado': Viaje.ESTADO_INICIADO,
            },
        )

        # ValidationError (normal y AJAX): viaje ya terminado
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_TERMINADO
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [
                (
                    'error',
                    'No se puede cambiar el estado de "terminado" '
                    'a "iniciado".',
                )
            ],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {
                'success': False,
                'message': (
                    'No se puede cambiar el estado de "terminado" '
                    'a "iniciado".'
                ),
            },
        )

    def test_vista_partir_viaje(self) -> None:
        """Caracteriza partir_viaje_view en todas sus ramas."""
        url = reverse('partir_viaje', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [
                (
                    'error',
                    'Solo el conductor del viaje puede actualizar su salida.',
                )
            ],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {
                'success': False,
                'message': (
                    'Solo el conductor del viaje puede actualizar su salida.'
                ),
            },
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('destinos_conductor'))
        mensaje_esperado = (
            '¡En camino! El viaje ahora figura en ruta hacia el destino.'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_esperado)],
        )

        # Exito AJAX
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_esperado,
                'estado': Viaje.ESTADO_EN_VIAJE,
            },
        )

        # ValidationError (normal y AJAX): viaje programado
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [
                (
                    'error',
                    'No se puede cambiar el estado de "programado" '
                    'a "en_viaje".',
                )
            ],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {
                'success': False,
                'message': (
                    'No se puede cambiar el estado de "programado" '
                    'a "en_viaje".'
                ),
            },
        )

    def test_vista_terminar_viaje(self) -> None:
        """Caracteriza terminar_viaje_view en todas sus ramas."""
        url = reverse('terminar_viaje', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_EN_VIAJE
        )

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', 'Solo el conductor del viaje puede finalizarlo.')],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {
                'success': False,
                'message': 'Solo el conductor del viaje puede finalizarlo.',
            },
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('destinos_conductor'))
        mensaje_esperado = (
            'El viaje ha finalizado con éxito. '
            '¡Gracias por compartir tu ruta!'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_esperado)],
        )

        # Exito AJAX
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_EN_VIAJE
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_esperado,
                'estado': Viaje.ESTADO_TERMINADO,
            },
        )

        # ValidationError (normal y AJAX): viaje programado
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [
                (
                    'error',
                    'No se puede cambiar el estado de "programado" '
                    'a "terminado".',
                )
            ],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {
                'success': False,
                'message': (
                    'No se puede cambiar el estado de "programado" '
                    'a "terminado".'
                ),
            },
        )

    def test_vista_marcar_descenso(self) -> None:
        """Caracteriza marcar_descenso_view en todas sus ramas."""
        url = reverse(
            'marcar_descenso', args=[self.viaje.id, self.pasajero.id]
        )
        self._verificar_get_y_post_anonimo(url)

        reserva = crear_reserva(
            self.viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.RESERVADO,
        )

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_perm = (
            'Solo el conductor del viaje puede registrar '
            'bajadas de pasajeros.'
        )
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', mensaje_perm)],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {'success': False, 'message': mensaje_perm},
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('destinos_conductor'))
        mensaje_ok = (
            f'Se registró la bajada de {self.pasajero.nombre_completo}.'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_ok)],
        )

        # Exito AJAX
        ReservaViaje.objects.filter(pk=reserva.id).update(
            estado=ReservaViaje.Estado.RESERVADO
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_ok,
                'estado_reserva': ReservaViaje.Estado.DESCENDIDO,
            },
        )

        # ValidationError (normal y AJAX): ya descendido
        mensaje_err = (
            'No se encontró una reserva activa para este pasajero '
            'en este viaje.'
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_err)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_err},
        )

    def test_vista_aceptar_reserva(self) -> None:
        """Caracteriza aceptar_reserva_view en todas sus ramas."""
        url = reverse(
            'aceptar_reserva', args=[self.viaje.id, self.pasajero.id]
        )
        url_destino = reverse(
            'viaje_activo_conductor', kwargs={'viaje_id': self.viaje.id}
        )
        self._verificar_get_y_post_anonimo(url)

        reserva = crear_reserva(
            self.viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.PENDIENTE,
        )

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_perm = (
            'Solo el conductor del viaje puede aceptar solicitudes.'
        )
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, url_destino)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', mensaje_perm)],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {'success': False, 'message': mensaje_perm},
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, url_destino)
        mensaje_ok = (
            f'Has aceptado a {self.pasajero.nombre_completo} en tu viaje.'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_ok)],
        )

        # Exito AJAX
        ReservaViaje.objects.filter(pk=reserva.id).update(
            estado=ReservaViaje.Estado.PENDIENTE
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_ok,
                'pasajero_id': self.pasajero.id,
            },
        )

        # ValidationError (normal y AJAX): sin solicitud pendiente
        mensaje_err = (
            'No se encontró una solicitud pendiente para este pasajero.'
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, url_destino)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_err)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_err},
        )

    def test_vista_rechazar_reserva(self) -> None:
        """Caracteriza rechazar_reserva_view en todas sus ramas."""
        url = reverse(
            'rechazar_reserva', args=[self.viaje.id, self.pasajero.id]
        )
        url_destino = reverse(
            'viaje_activo_conductor', kwargs={'viaje_id': self.viaje.id}
        )
        self._verificar_get_y_post_anonimo(url)

        reserva = crear_reserva(
            self.viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.PENDIENTE,
        )

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_perm = (
            'Solo el conductor del viaje puede rechazar solicitudes.'
        )
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, url_destino)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', mensaje_perm)],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {'success': False, 'message': mensaje_perm},
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_ok = self.client.post(url, {'motivo': 'Cambio de horario'})
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, url_destino)
        mensaje_ok = (
            f'Has rechazado la solicitud de '
            f'{self.pasajero.nombre_completo}. El cupo ha sido liberado.'
        )
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_ok)],
        )

        # Exito AJAX
        ReservaViaje.objects.filter(pk=reserva.id).update(
            estado=ReservaViaje.Estado.PENDIENTE
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_ok,
                'pasajero_id': self.pasajero.id,
            },
        )

        # ValidationError (normal y AJAX)
        mensaje_err = (
            'No se encontró una solicitud pendiente para este pasajero.'
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, url_destino)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_err)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_err},
        )

    def test_vista_confirmar_llegada(self) -> None:
        """Caracteriza confirmar_llegada_view en todas sus ramas."""
        url = reverse('confirmar_llegada', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        # Usuario sin reserva en el viaje (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_sin_res = (
            'No tienes ninguna reserva registrada en este viaje.'
        )
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', mensaje_sin_res)],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {'success': False, 'message': mensaje_sin_res},
        )

        # Exito normal y AJAX
        reserva = crear_reserva(
            self.viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.DESCENDIDO,
        )
        iniciar_sesion_cliente(self.client, self.pasajero)
        mensaje_ok = '¡Has confirmado tu llegada conforme!'

        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_ok)],
        )

        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_ok,
                'estado_reserva': ReservaViaje.Estado.CONFIRMADO,
            },
        )

        # ValidationError: reserva en PENDIENTE (no activa para confirmar)
        ReservaViaje.objects.filter(pk=reserva.id).update(
            estado=ReservaViaje.Estado.PENDIENTE
        )
        mensaje_inactiva = (
            'No puedes confirmar la llegada si la reserva no está activa.'
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_inactiva)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_inactiva},
        )

    def test_vista_reservar_viaje(self) -> None:
        """Caracteriza reservar_viaje incluyendo error 500 inesperado."""
        url = reverse('reservar_viaje', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        # Conductor intentando reservar su propio viaje (ValidationError)
        iniciar_sesion_cliente(self.client, self.conductor)
        mensaje_propio = 'No puedes reservar un cupo en tu propio viaje.'
        resp_propio = self.client.post(url)
        self.assertEqual(resp_propio.status_code, 302)
        self.assertEqual(resp_propio.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_propio),
            [('error', mensaje_propio)],
        )

        resp_propio_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_propio_ajax.status_code, 400)
        self.assertEqual(
            resp_propio_ajax.json(),
            {'success': False, 'message': mensaje_propio},
        )

        # Exito normal
        iniciar_sesion_cliente(self.client, self.pasajero)
        mensaje_ok = '¡Cupo reservado con éxito!'
        resp_ok = self.client.post(url, {'punto_bajada': 'Paradero 1'})
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_ok)],
        )

        # Exito AJAX (con el segundo pasajero)
        iniciar_sesion_cliente(self.client, self.intruso)
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {'success': True, 'message': mensaje_ok},
        )

        # Excepcion general inesperada (normal y AJAX)
        mensaje_500 = (
            'Ocurrió un error al procesar la reserva. '
            'Inténtalo nuevamente.'
        )
        with patch.object(
            servicios_viaje,
            'reservar_cupo',
            side_effect=RuntimeError('Fallo inesperado'),
        ):
            resp_500 = self.client.post(url)
            self.assertEqual(resp_500.status_code, 302)
            self.assertEqual(
                extraer_mensajes_respuesta(resp_500),
                [('error', mensaje_500)],
            )

            resp_500_ajax = self.client.post(url, **CABECERA_AJAX)
            self.assertEqual(resp_500_ajax.status_code, 500)
            self.assertEqual(
                resp_500_ajax.json(),
                {'success': False, 'message': mensaje_500},
            )

    def test_vista_cancelar_reserva(self) -> None:
        """Caracteriza cancelar_reserva con y sin penalizacion."""
        url = reverse('cancelar_reserva', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        # Usuario sin reserva (ValidationError normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_sin = (
            'No tienes una reserva o solicitud activa en este viaje.'
        )
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(resp_err.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_sin)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_sin},
        )

        # Exito sin penalizacion (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.pasajero)
        crear_reserva(
            self.viaje,
            self.pasajero,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        mensaje_sin_pen = 'Tu reserva fue cancelada exitosamente.'
        resp_ok = self.client.post(url)
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('inicio_pasajero'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_sin_pen)],
        )

        # El mismo pasajero vuelve a reservar tras haber cancelado
        reserva_reiterada = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero
        )
        self.assertEqual(
            ReservaViaje.objects.filter(
                viaje=self.viaje, pasajero=self.pasajero
            ).count(),
            1,
        )
        reserva_reiterada.estado = ReservaViaje.Estado.RESERVADO
        reserva_reiterada.save()
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_sin_pen,
                'penalizado': False,
            },
        )

        # Exito CON penalizacion (normal con messages.warning y AJAX)
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )
        reserva_pen = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero
        )
        self.assertEqual(
            ReservaViaje.objects.filter(
                viaje=self.viaje, pasajero=self.pasajero
            ).count(),
            1,
        )
        reserva_pen.estado = ReservaViaje.Estado.RESERVADO
        reserva_pen.save()
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        mensaje_con_pen = (
            'Tu reserva fue cancelada. Ten presente que aplicó '
            'penalización por cancelación tardía.'
        )
        resp_pen = self.client.post(url)
        self.assertEqual(resp_pen.status_code, 302)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_pen),
            [('warning', mensaje_con_pen)],
        )

        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_PROGRAMADO
        )
        reserva_pen_ajax = servicios_viaje.reservar_cupo(
            self.viaje.id, self.pasajero
        )
        self.assertEqual(
            ReservaViaje.objects.filter(
                viaje=self.viaje, pasajero=self.pasajero
            ).count(),
            1,
        )
        reserva_pen_ajax.estado = ReservaViaje.Estado.RESERVADO
        reserva_pen_ajax.save()
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        resp_pen_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_pen_ajax.status_code, 200)
        self.assertEqual(
            resp_pen_ajax.json(),
            {
                'success': True,
                'message': mensaje_con_pen,
                'penalizado': True,
            },
        )

    def test_vista_eliminar_viaje(self) -> None:
        """Caracteriza eliminar_viaje (cancelacion por conductor)."""
        url = reverse('eliminar_viaje', args=[self.viaje.id])
        self._verificar_get_y_post_anonimo(url)

        # Usuario no autorizado (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.intruso)
        mensaje_perm = 'Solo el conductor puede cancelar este viaje.'
        resp_no_aut = self.client.post(url)
        self.assertEqual(resp_no_aut.status_code, 302)
        self.assertEqual(resp_no_aut.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_no_aut),
            [('error', mensaje_perm)],
        )

        resp_no_aut_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_no_aut_ajax.status_code, 400)
        self.assertEqual(
            resp_no_aut_ajax.json(),
            {'success': False, 'message': mensaje_perm},
        )

        # Exito sin penalizacion (normal y AJAX)
        iniciar_sesion_cliente(self.client, self.conductor)
        mensaje_base = (
            'El viaje ha sido cancelado y los pasajeros han sido '
            'notificados.'
        )
        resp_ok = self.client.post(url, {'motivo': 'Lluvia'})
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('destinos_conductor'))
        self.assertEqual(
            extraer_mensajes_respuesta(resp_ok),
            [('success', mensaje_base)],
        )

        # Exito CON penalizacion en AJAX
        Viaje.objects.filter(pk=self.viaje.id).update(
            estado=Viaje.ESTADO_INICIADO
        )
        mensaje_pen = (
            mensaje_base
            + ' Aplica penalización por cancelación con el viaje ya '
            'iniciado.'
        )
        resp_ok_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_ok_ajax.status_code, 200)
        self.assertEqual(
            resp_ok_ajax.json(),
            {
                'success': True,
                'message': mensaje_pen,
                'penalizado': True,
            },
        )

        # ValidationError (ya cancelado, normal y AJAX)
        mensaje_err = 'El viaje ya se encuentra terminado o cancelado.'
        resp_err = self.client.post(url)
        self.assertEqual(resp_err.status_code, 302)
        self.assertEqual(
            extraer_mensajes_respuesta(resp_err),
            [('error', mensaje_err)],
        )

        resp_err_ajax = self.client.post(url, **CABECERA_AJAX)
        self.assertEqual(resp_err_ajax.status_code, 400)
        self.assertEqual(
            resp_err_ajax.json(),
            {'success': False, 'message': mensaje_err},
        )
