"""Pruebas de caracterizacion para vistas de consulta y contexto (2.3)."""
from django.test import TestCase
from django.urls import reverse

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


class PruebasVistasConsultasYContexto(TestCase):
    """Congela las claves y conteos del contexto en vistas de consulta."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Crea un conjunto de datos determinista en varios estados."""
        cls.conductor = crear_conductor(
            username='conductor_ctx',
            nombre_completo='Conductor Contexto',
            patente='ABCD12',
        )
        cls.otro_conductor = crear_conductor(
            username='otro_conductor_ctx',
            nombre_completo='Otro Conductor',
            patente='XY9',
        )
        cls.pasajero1 = crear_usuario(
            username='pasajero1_ctx',
            nombre_completo='Pasajero Uno',
        )
        cls.pasajero2 = crear_usuario(
            username='pasajero2_ctx',
            nombre_completo='Pasajero Dos',
        )
        cls.pasajero3 = crear_usuario(
            username='pasajero3_ctx',
            nombre_completo='Pasajero Tres',
        )
        cls.pasajero_sin_reserva = crear_usuario(
            username='pasajero_externo_ctx',
            nombre_completo='Pasajero Externo',
        )

        # Viajes conducidos por cls.conductor
        cls.viaje_prog = crear_viaje(
            conductor=cls.conductor,
            origen='Estacionamiento Inacap',
            destino='Coronel',
            estado=Viaje.ESTADO_PROGRAMADO,
        )
        cls.viaje_iniciado = crear_viaje(
            conductor=cls.conductor,
            origen='Concepcion',
            destino='Talcahuano',
            estado=Viaje.ESTADO_INICIADO,
        )
        cls.viaje_terminado = crear_viaje(
            conductor=cls.conductor,
            origen='Concepcion',
            destino='Chiguayante',
            estado=Viaje.ESTADO_TERMINADO,
        )
        cls.viaje_cancelado = crear_viaje(
            conductor=cls.conductor,
            origen='Concepcion',
            destino='Penco',
            estado=Viaje.ESTADO_CANCELADO,
        )

        # Viajes conducidos por cls.otro_conductor para probar rol pasajero
        cls.viaje_ajeno_en_viaje = crear_viaje(
            conductor=cls.otro_conductor,
            origen='San Pedro',
            destino='Lota',
            estado=Viaje.ESTADO_EN_VIAJE,
        )
        cls.viaje_ajeno_prog = crear_viaje(
            conductor=cls.otro_conductor,
            origen='San Pedro',
            destino='Arauco',
            estado=Viaje.ESTADO_PROGRAMADO,
        )

        # Reservas en viaje_iniciado (de cls.conductor)
        cls.res_pendiente = crear_reserva(
            cls.viaje_iniciado,
            cls.pasajero1,
            estado=ReservaViaje.Estado.PENDIENTE,
        )
        cls.res_reservada = crear_reserva(
            cls.viaje_iniciado,
            cls.pasajero2,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        cls.res_descendida = crear_reserva(
            cls.viaje_iniciado,
            cls.pasajero3,
            estado=ReservaViaje.Estado.DESCENDIDO,
        )

        # Reservas de cls.conductor cuando actua como pasajero en viajes ajenos
        cls.res_cond_como_pas_activo = crear_reserva(
            cls.viaje_ajeno_en_viaje,
            cls.conductor,
            estado=ReservaViaje.Estado.RESERVADO,
        )
        cls.res_cond_como_pas_cancelado = crear_reserva(
            cls.viaje_ajeno_prog,
            cls.conductor,
            estado=ReservaViaje.Estado.CANCELADO,
        )

    def test_home_pasajero_busqueda_reservas_y_estado_vacio(self) -> None:
        """Verifica contexto de homePasajero (activos, q y mi_reserva)."""
        iniciar_sesion_cliente(self.client, self.pasajero2)
        url = reverse('inicio_pasajero')

        # 1. Sin filtro q: devuelve solo viajes con activo=True (4 viajes)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        viajes_ctx = list(resp.context['viajes'])
        self.assertEqual(len(viajes_ctx), 4)
        self.assertIsNone(resp.context['error'])
        self.assertIsNone(resp.context['nohayviajes'])

        mapa_mi_reserva = {v.id: v.mi_reserva for v in viajes_ctx}
        self.assertEqual(
            mapa_mi_reserva[self.viaje_iniciado.id],
            self.res_reservada,
        )
        self.assertIsNone(mapa_mi_reserva[self.viaje_prog.id])

        # 2. Con filtro q que coincide
        resp_q = self.client.get(url, {'q': 'Coronel'})
        self.assertEqual(resp_q.status_code, 200)
        self.assertEqual(
            [v.id for v in resp_q.context['viajes']],
            [self.viaje_prog.id],
        )
        self.assertIsNone(resp_q.context['error'])

        # 3. Con filtro q sin coincidencias -> error='No se encontraron viajes'
        resp_sin_q = self.client.get(url, {'q': 'DestinoInexistenteXYZ'})
        self.assertEqual(resp_sin_q.status_code, 200)
        self.assertEqual(len(resp_sin_q.context['viajes']), 0)
        self.assertEqual(
            resp_sin_q.context['error'], 'No se encontraron viajes'
        )

        # 4. Sin ningún viaje activo en BD -> nohayviajes
        Viaje.objects.all().update(activo=False)
        resp_vacio = self.client.get(url)
        self.assertEqual(resp_vacio.status_code, 200)
        self.assertEqual(
            resp_vacio.context['nohayviajes'],
            'Estamos a la espera de nuevos viajes',
        )

    def test_vista_destinos_con_y_sin_viajes(self) -> None:
        """Verifica contexto de vista_destinos (viajes y nohayviajes)."""
        url = reverse('destinos_conductor')

        # Conductor con 4 viajes creados (2 activos: programado e iniciado)
        iniciar_sesion_cliente(self.client, self.conductor)
        resp_con = self.client.get(url)
        self.assertEqual(resp_con.status_code, 200)
        self.assertEqual(resp_con.context['viajes'].count(), 2)
        self.assertIsNone(resp_con.context['nohayviajes'])

        # Usuario sin viajes conducidos
        iniciar_sesion_cliente(self.client, self.pasajero1)
        resp_sin = self.client.get(url)
        self.assertEqual(resp_sin.status_code, 200)
        self.assertEqual(resp_sin.context['viajes'].count(), 0)
        self.assertEqual(
            resp_sin.context['nohayviajes'],
            'En este momento no tienes ningún viaje registrado',
        )

    def test_vista_destinos_excluye_viajes_inactivos(self) -> None:
        """Verifica que vista_destinos excluya viajes con activo=False."""
        url = reverse('destinos_conductor')
        iniciar_sesion_cliente(self.client, self.conductor)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        ids_esperados = {self.viaje_prog.id, self.viaje_iniciado.id}
        ids_obtenidos = {v.id for v in resp.context['viajes']}
        self.assertEqual(ids_obtenidos, ids_esperados)

    def test_historial_viajes_conteos_y_clasificacion_por_estado(
        self,
    ) -> None:
        """Verifica las 12 claves del contexto de historial_viajes."""
        iniciar_sesion_cliente(self.client, self.conductor)
        # 1 sesion, 1 usuario auth, 1 viajes_conductor, 1 reservas_pasajero
        with self.assertNumQueries(4):
            resp = self.client.get(reverse('historial_viajes'))
        self.assertEqual(resp.status_code, 200)

        ctx = resp.context
        self.assertEqual(
            [v.id for v in ctx['activos_conductor']],
            [self.viaje_iniciado.id],
        )
        self.assertEqual(
            [r.id for r in ctx['activos_pasajero']],
            [self.res_cond_como_pas_activo.id],
        )
        self.assertEqual(
            [v.id for v in ctx['proximos_conductor']],
            [self.viaje_prog.id],
        )
        self.assertEqual(list(ctx['proximos_pasajero']), [])
        self.assertEqual(
            [v.id for v in ctx['terminados_conductor']],
            [self.viaje_terminado.id],
        )
        self.assertEqual(list(ctx['terminados_pasajero']), [])
        self.assertEqual(
            [v.id for v in ctx['cancelados_conductor']],
            [self.viaje_cancelado.id],
        )
        self.assertEqual(
            [r.id for r in ctx['cancelados_pasajero']],
            [self.res_cond_como_pas_cancelado.id],
        )

        self.assertEqual(ctx['total_activos'], 2)
        self.assertEqual(ctx['total_proximos'], 1)
        self.assertEqual(ctx['total_terminados'], 1)
        self.assertEqual(ctx['total_cancelados'], 2)

    def test_vista_viaje_activo_conductor_contexto_y_permisos(self) -> None:
        """Verifica contexto de vista_viaje_activo_conductor y 404 ajeno."""
        url = reverse(
            'viaje_activo_conductor', args=[self.viaje_iniciado.id]
        )

        # Usuario que no es el conductor recibe 404
        iniciar_sesion_cliente(self.client, self.otro_conductor)
        self.assertEqual(self.client.get(url).status_code, 404)

        # Conductor propietario recibe contexto con conteos exactos
        iniciar_sesion_cliente(self.client, self.conductor)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        ctx = resp.context
        self.assertEqual(ctx['viaje'], self.viaje_iniciado)
        self.assertEqual(ctx['reservas'].count(), 3)
        self.assertEqual(
            [r.id for r in ctx['solicitudes_pendientes']],
            [self.res_pendiente.id],
        )
        # pasajeros_confirmados incluye RESERVADO, A_BORDO, DESCENDIDO,
        # CONFIRMADO (2 en este viaje: res_reservada y res_descendida)
        self.assertEqual(ctx['pasajeros_confirmados'].count(), 2)
        # pasajeros_count cuenta solo RESERVADO y A_BORDO (1: res_reservada)
        self.assertEqual(ctx['pasajeros_count'], 1)
        self.assertContains(resp, 'href="tel:133"')
        self.assertContains(resp, 'Llamar a Emergencias (133)')

    def test_vista_seguimiento_pasajero_permisos_y_patente(self) -> None:
        """Caracteriza vista_seguimiento_pasajero y exposicion de patente."""
        url_iniciado = reverse(
            'seguimiento_pasajero', args=[self.viaje_iniciado.id]
        )

        # 1. Pasajero sin reserva confirmada (o en PENDIENTE) es redirigido
        # con mensaje o recibe 403 estructurado en AJAX
        for usuario_no_autorizado in (
            self.pasajero_sin_reserva,
            self.pasajero1,
        ):
            with self.subTest(usuario=usuario_no_autorizado.username):
                iniciar_sesion_cliente(self.client, usuario_no_autorizado)
                # Peticion normal GET redirige con mensaje amigable
                resp_redireccion = self.client.get(url_iniciado)
                self.assertEqual(resp_redireccion.status_code, 302)
                self.assertEqual(
                    resp_redireccion.url, reverse('inicio_pasajero')
                )
                self.assertEqual(
                    extraer_mensajes_respuesta(resp_redireccion),
                    [(
                        'error',
                        'No tienes una reserva activa para seguir este viaje.',
                    )],
                )

                # Peticion AJAX GET retorna 403 con JSON estructurado
                resp_ajax = self.client.get(url_iniciado, **CABECERA_AJAX)
                self.assertEqual(resp_ajax.status_code, 403)
                self.assertEqual(
                    resp_ajax.json(),
                    {
                        'success': False,
                        'message': (
                            'No tienes una reserva activa para seguir este '
                            'viaje.'
                        ),
                    },
                )

        # 2. Pasajero con reserva confirmada recibe 200 y contexto completo
        iniciar_sesion_cliente(self.client, self.pasajero2)
        resp_ok = self.client.get(url_iniciado)
        self.assertEqual(resp_ok.status_code, 200)
        ctx = resp_ok.context
        self.assertEqual(ctx['viaje'], self.viaje_iniciado)
        self.assertEqual(ctx['reserva'], self.res_reservada)
        self.assertEqual(ctx['conductor'], self.conductor)
        self.assertEqual(ctx['patente_ofuscada'], 'AB • • 12')
        self.assertNotIn('patente_real', ctx)
        self.assertContains(resp_ok, 'href="tel:133"')
        self.assertContains(resp_ok, 'Llamar a Emergencias (133)')

        # 3. Conductor del viaje tambien puede ver seguimiento; si patente < 4
        # caracteres, patente_ofuscada == patente_original
        url_ajeno = reverse(
            'seguimiento_pasajero', args=[self.viaje_ajeno_en_viaje.id]
        )
        iniciar_sesion_cliente(self.client, self.otro_conductor)
        resp_corta = self.client.get(url_ajeno)
        self.assertEqual(resp_corta.status_code, 200)
        self.assertEqual(resp_corta.context['patente_ofuscada'], 'XY9')
        self.assertNotIn('patente_real', resp_corta.context)

    def test_vista_seguimiento_pasajero_boton_llegada_en_viaje_y_terminado(
        self,
    ) -> None:
        """Verifica boton de llegada en estados en_viaje y terminado."""
        reserva_viaje = crear_reserva(
            self.viaje_ajeno_en_viaje,
            self.pasajero1,
            estado=ReservaViaje.Estado.A_BORDO,
        )
        iniciar_sesion_cliente(self.client, self.pasajero1)
        url_en_viaje = reverse(
            'seguimiento_pasajero', args=[self.viaje_ajeno_en_viaje.id]
        )
        resp = self.client.get(url_en_viaje)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="btn-confirmar-llegada"')
        self.assertContains(resp, '¡Llegué a mi destino!')

        # Al confirmar la reserva, desaparece el boton y se muestra alerta
        reserva_viaje.estado = ReservaViaje.Estado.CONFIRMADO
        reserva_viaje.save(update_fields=['estado'])
        resp_confirmado = self.client.get(url_en_viaje)
        self.assertEqual(resp_confirmado.status_code, 200)
        self.assertNotContains(resp_confirmado, 'id="btn-confirmar-llegada"')
        self.assertContains(resp_confirmado, 'Llegada confirmada:')
