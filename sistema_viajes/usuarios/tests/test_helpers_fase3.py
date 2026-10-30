"""Pruebas unitarias para los helpers de servicios_viaje y filtros_eventos."""
from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.test import TestCase

from usuarios import servicios_viaje
from usuarios.constantes import PRIORIDAD_ALERTA_ALTA
from usuarios.filtros_eventos import (
    aplicar_filtros_eventos,
    aplicar_filtros_sede_y_fecha,
)
from usuarios.models import Alerta, RegistroEventoViaje, ReservaViaje, Viaje
from usuarios.services import FiltrosDashboard
from usuarios.tests.datos_panel import (
    FECHA_DIA_1,
    FECHA_DIA_2,
    construir_escenario_panel,
)
from usuarios.tests.utilidades import (
    crear_conductor,
    crear_reserva,
    crear_usuario,
    crear_viaje,
)


class PruebasHelpersServiciosViaje(TestCase):
    """Verifica helpers de bloqueo, validacion de conductor y alertas."""

    def setUp(self) -> None:
        self.conductor = crear_conductor(username='cond_hlp3')
        self.otro_conductor = crear_conductor(username='otro_cond_hlp3')
        self.viaje = crear_viaje(self.conductor, cupos=4)

    def test_obtener_viaje_bloqueado_y_conductor(self) -> None:
        with transaction.atomic():
            viaje = servicios_viaje._obtener_viaje_bloqueado(self.viaje.id)
            self.assertEqual(viaje.id, self.viaje.id)

            with self.assertRaisesMessage(
                ValidationError, 'El viaje solicitado no existe.'
            ):
                servicios_viaje._obtener_viaje_bloqueado(999999)

            viaje_cond = servicios_viaje._obtener_viaje_bloqueado_conductor(
                self.viaje.id,
                self.conductor,
                'Mensaje personalizado de permiso.',
            )
            self.assertEqual(viaje_cond.id, self.viaje.id)

            with self.assertRaisesMessage(
                PermissionDenied, 'Mensaje personalizado de permiso.'
            ):
                servicios_viaje._obtener_viaje_bloqueado_conductor(
                    self.viaje.id,
                    self.otro_conductor,
                    'Mensaje personalizado de permiso.',
                )

    def test_obtener_reserva_bloqueada_y_descenso_desde_a_bordo(self) -> None:
        pasajero = crear_usuario(username='pas_abordo_hlp3')
        reserva = crear_reserva(
            self.viaje, pasajero, estado=ReservaViaje.Estado.A_BORDO
        )

        with transaction.atomic():
            encontrada = servicios_viaje._obtener_reserva_bloqueada(
                self.viaje,
                'Error reserva no encontrada.',
                pasajero_id=pasajero.id,
                estado=ReservaViaje.Estado.A_BORDO,
            )
            self.assertEqual(encontrada.id, reserva.id)

            with self.assertRaisesMessage(
                ValidationError, 'Error reserva no encontrada.'
            ):
                servicios_viaje._obtener_reserva_bloqueada(
                    self.viaje,
                    'Error reserva no encontrada.',
                    pasajero_id=pasajero.id,
                    estado=ReservaViaje.Estado.PENDIENTE,
                )

        actualizada = servicios_viaje.marcar_pasajero_descendido(
            self.viaje.id, self.conductor, pasajero.id
        )
        self.assertEqual(actualizada.estado, ReservaViaje.Estado.DESCENDIDO)

    def test_listas_pasajeros_excluyen_estados_no_elegibles_y_notifican(
        self,
    ) -> None:
        estados = [
            ('pend', ReservaViaje.Estado.PENDIENTE),
            ('res', ReservaViaje.Estado.RESERVADO),
            ('abordo', ReservaViaje.Estado.A_BORDO),
            ('desc', ReservaViaje.Estado.DESCENDIDO),
            ('conf', ReservaViaje.Estado.CONFIRMADO),
            ('canc', ReservaViaje.Estado.CANCELADO),
            ('rech', ReservaViaje.Estado.RECHAZADO),
        ]
        usuarios_por_clave = {}
        for clave, estado in estados:
            usuario = crear_usuario(username=f'pas_{clave}_hlp3')
            usuarios_por_clave[clave] = usuario
            crear_reserva(self.viaje, usuario, estado=estado)

        reservados = servicios_viaje._obtener_pasajeros_reservados(self.viaje)
        self.assertEqual(
            {u.username for u in reservados},
            {'pas_res_hlp3', 'pas_abordo_hlp3', 'pas_desc_hlp3'},
        )

        afectados = servicios_viaje._obtener_pasajeros_afectados_cancelacion(
            self.viaje
        )
        self.assertEqual(
            {u.username for u in afectados},
            {'pas_pend_hlp3', 'pas_res_hlp3', 'pas_abordo_hlp3'},
        )

        servicios_viaje._notificar_pasajeros_viaje(
            viaje=self.viaje,
            pasajeros=reservados,
            titulo='Aviso de ruta',
            mensaje='Mensaje de prueba',
            tipo='viaje_iniciado',
            prioridad=PRIORIDAD_ALERTA_ALTA,
            enlace_accion='/seguimiento/1/',
        )
        alertas = Alerta.objects.filter(
            viaje=self.viaje, tipo='viaje_iniciado'
        )
        self.assertEqual(alertas.count(), 3)
        self.assertEqual(
            {a.usuario.username for a in alertas},
            {'pas_res_hlp3', 'pas_abordo_hlp3', 'pas_desc_hlp3'},
        )


class PruebasHelpersFiltrosEventos(TestCase):
    """Verifica aplicar_filtros_eventos y aplicar_filtros_sede_y_fecha."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.escenario = construir_escenario_panel()

    def test_aplicar_filtros_eventos_combinaciones(self) -> None:
        base = RegistroEventoViaje.objects.all()
        sin_filtros = aplicar_filtros_eventos(base, FiltrosDashboard())
        self.assertEqual(sin_filtros.count(), base.count())

        por_temuco = aplicar_filtros_eventos(
            base,
            FiltrosDashboard(
                fecha_desde=FECHA_DIA_1,
                fecha_hasta=FECHA_DIA_2,
                sede='Temuco',
            ),
        )
        self.assertEqual(por_temuco.count(), 3)

        activos_conductor = aplicar_filtros_eventos(
            base,
            FiltrosDashboard(estado_viaje='activo', rol='conductor'),
        )
        self.assertTrue(
            all(
                e.viaje is not None
                and e.viaje.activo
                and e.viaje.conductor_id is not None
                for e in activos_conductor
            )
        )

        inactivos_pasajero = aplicar_filtros_eventos(
            base,
            FiltrosDashboard(estado_viaje='inactivo', rol='pasajero'),
        )
        self.assertTrue(
            all(
                e.viaje is not None
                and not e.viaje.activo
                and e.usuario_afectado_id is not None
                for e in inactivos_pasajero
            )
        )

    def test_aplicar_filtros_sede_y_fecha_con_none_y_con_filtros(self) -> None:
        base_viajes = Viaje.objects.all()
        sin_filtro = aplicar_filtros_sede_y_fecha(
            base_viajes, None, 'conductor__sede', 'creado_en'
        )
        self.assertEqual(sin_filtro.count(), base_viajes.count())

        con_sede = aplicar_filtros_sede_y_fecha(
            base_viajes,
            FiltrosDashboard(
                sede='Temuco',
                fecha_desde=FECHA_DIA_1,
                fecha_hasta=FECHA_DIA_2,
            ),
            'conductor__sede',
            'eventos_trazabilidad__ocurrido_en',
        )
        self.assertEqual(
            list(con_sede.distinct()),
            [self.escenario.viaje_terminado_temuco],
        )

