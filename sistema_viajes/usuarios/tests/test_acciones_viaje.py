"""Pruebas unitarias de decoradores y ejecucion de acciones de viaje (M4)."""
from __future__ import annotations

import json
from unittest.mock import patch

from django.contrib.messages import get_messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from usuarios.acciones_viaje import (
    ResultadoAccionViaje,
    ejecutar_accion_viaje,
    responder_error_accion_viaje,
)
from usuarios.decoradores import solo_post
from usuarios.tests.utilidades import (
    CABECERA_AJAX,
    crear_conductor,
    crear_usuario,
    crear_viaje,
)


class PruebasDecoradorSoloPost(SimpleTestCase):
    """Verifica el contrato HTTP 400 del decorador solo_post."""

    def setUp(self) -> None:
        self.fabrica = RequestFactory()

    def test_rechaza_get_put_y_delete_con_400_y_mensaje_fijo(self) -> None:
        @solo_post
        def vista_ejemplo(request: HttpRequest) -> HttpResponse:
            return HttpResponse('ok')

        for metodo in ('get', 'put', 'delete'):
            with self.subTest(metodo=metodo):
                peticion = getattr(self.fabrica, metodo)('/ruta/')
                respuesta = vista_ejemplo(peticion)
                self.assertEqual(respuesta.status_code, 400)
                self.assertEqual(
                    respuesta.content.decode('utf-8'),
                    'Método no permitido.',
                )

    def test_permite_post_y_reenvia_argumentos(self) -> None:
        @solo_post
        def vista_con_args(
            request: HttpRequest, viaje_id: int, modo: str = 'normal'
        ) -> HttpResponse:
            """Docstring de prueba."""
            return HttpResponse(f'{viaje_id}:{modo}')

        peticion = self.fabrica.post('/ruta/')
        respuesta = vista_con_args(peticion, 42, modo='ajax')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.content.decode('utf-8'), '42:ajax')
        self.assertEqual(vista_con_args.__name__, 'vista_con_args')
        self.assertEqual(vista_con_args.__doc__, 'Docstring de prueba.')


class PruebasEjecutarAccionViajeUnitarias(TestCase):
    """Verifica ejecutar_accion_viaje y responder_error_accion_viaje."""

    def setUp(self) -> None:
        self.conductor = crear_conductor(username='conductor_acc')
        self.pasajero = crear_usuario(username='pasajero_acc')
        self.viaje = crear_viaje(self.conductor)

    def test_exito_ajax_combina_datos_extra(self) -> None:
        peticion = self.client.post(
            reverse('inicio_pasajero'), **CABECERA_AJAX
        ).wsgi_request

        def _accion() -> ResultadoAccionViaje:
            return ('Accion exitosa', {'estado': 'iniciado', 'cupos': 3}, True)

        respuesta = ejecutar_accion_viaje(
            peticion,
            _accion,
            'inicio_pasajero',
            excepciones_controladas=(ValidationError,),
        )
        self.assertEqual(respuesta.status_code, 200)
        datos = json.loads(respuesta.content.decode('utf-8'))
        self.assertEqual(
            datos,
            {
                'success': True,
                'message': 'Accion exitosa',
                'estado': 'iniciado',
                'cupos': 3,
            },
        )

    def test_exito_no_ajax_registra_success_y_warning_segun_bandera(
        self,
    ) -> None:
        self.client.force_login(self.pasajero)
        peticion = self.client.post(reverse('inicio_pasajero')).wsgi_request

        def _accion_success() -> ResultadoAccionViaje:
            return ('Mensaje exito', {}, False)

        def _accion_warning() -> ResultadoAccionViaje:
            return ('Mensaje advertencia', {}, True)

        respuesta_ok = ejecutar_accion_viaje(
            peticion,
            _accion_success,
            'viaje_activo_conductor',
            excepciones_controladas=(ValidationError,),
            viaje_id=self.viaje.id,
        )
        self.assertEqual(respuesta_ok.status_code, 302)
        self.assertEqual(
            respuesta_ok['Location'],
            reverse(
                'viaje_activo_conductor', kwargs={'viaje_id': self.viaje.id}
            ),
        )

        respuesta_warn = ejecutar_accion_viaje(
            peticion,
            _accion_warning,
            'inicio_pasajero',
            excepciones_controladas=(ValidationError,),
        )
        self.assertEqual(respuesta_warn.status_code, 302)
        mensajes = [
            (m.level_tag, str(m)) for m in get_messages(peticion)
        ]
        self.assertIn(('success', 'Mensaje exito'), mensajes)
        self.assertIn(('warning', 'Mensaje advertencia'), mensajes)

    def test_extraccion_mensaje_error_simple_y_multiple(self) -> None:
        peticion_ajax = self.client.post(
            reverse('inicio_pasajero'), **CABECERA_AJAX
        ).wsgi_request

        error_simple = ValidationError('Error unico')
        resp_simple = responder_error_accion_viaje(
            peticion_ajax, error_simple, 'inicio_pasajero'
        )
        self.assertEqual(resp_simple.status_code, 400)
        self.assertEqual(
            json.loads(resp_simple.content.decode('utf-8')),
            {'success': False, 'message': 'Error unico'},
        )

        error_multiple = ValidationError(['Error 1', 'Error 2'])
        resp_multiple = responder_error_accion_viaje(
            peticion_ajax, error_multiple, 'inicio_pasajero'
        )
        self.assertEqual(resp_multiple.status_code, 400)
        self.assertEqual(
            json.loads(resp_multiple.content.decode('utf-8')),
            {'success': False, 'message': str(error_multiple)},
        )

    def test_excepcion_no_controlada_se_propaga(self) -> None:
        peticion = self.client.post(
            reverse('inicio_pasajero'), **CABECERA_AJAX
        ).wsgi_request

        def _accion_prohibida() -> ResultadoAccionViaje:
            raise PermissionDenied('Sin permiso')

        with self.assertRaises(PermissionDenied):
            ejecutar_accion_viaje(
                peticion,
                _accion_prohibida,
                'inicio_pasajero',
                excepciones_controladas=(ValidationError,),
            )

    def test_vistas_con_solo_validation_error_no_capturan_permission_denied(
        self,
    ) -> None:
        self.client.force_login(self.pasajero)
        argumentos = {'viaje_id': self.viaje.id}

        with patch(
            'usuarios.servicios_viaje.confirmar_llegada_pasajero',
            side_effect=PermissionDenied('Denegado en confirmar_llegada'),
        ):
            url_confirmar = reverse('confirmar_llegada', kwargs=argumentos)
            respuesta_confirmar = self.client.post(
                url_confirmar, **CABECERA_AJAX
            )
            self.assertEqual(respuesta_confirmar.status_code, 403)

        with patch(
            'usuarios.servicios_viaje.cancelar_reserva_pasajero',
            side_effect=PermissionDenied('Denegado en cancelar_reserva'),
        ):
            url_cancelar = reverse('cancelar_reserva', kwargs=argumentos)
            respuesta_cancelar = self.client.post(
                url_cancelar, **CABECERA_AJAX
            )
            self.assertEqual(respuesta_cancelar.status_code, 403)

        with patch(
            'usuarios.servicios_viaje.reservar_cupo',
            side_effect=PermissionDenied('Denegado en reservar_viaje'),
        ):
            url_reservar = reverse('reservar_viaje', kwargs=argumentos)
            respuesta_reservar = self.client.post(
                url_reservar, **CABECERA_AJAX
            )
            self.assertEqual(respuesta_reservar.status_code, 500)
