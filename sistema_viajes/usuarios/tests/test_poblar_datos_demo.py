"""Pruebas del comando de gestion poblar_datos_demo."""
from __future__ import annotations

import io
import os
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase

from alertas.models import Alerta
from cuentas.models import Usuario
from reputacion.models import (
    EvaluacionUsuario,
    OtorgamientoRecompensa,
    Recompensa,
)
from trazabilidad.models import RegistroEventoViaje
from usuarios.management.commands.poblar_datos_demo import (
    PREFIJO_DEMO,
    PREFIJO_RECOMPENSA_DEMO,
    SEDE_CHILLAN,
    SEDE_CONCEPCION,
    SEDE_LOS_ANGELES,
    SEDE_SAN_PEDRO,
    SEDE_TEMUCO,
    TOTAL_CONDUCTORES_DEMO,
    TOTAL_PASAJEROS_DEMO,
    TOTAL_USUARIOS_DEMO,
    VARIABLE_ENTORNO_CLAVE,
)
from usuarios.tests.utilidades import crear_usuario
from viajes.models import (
    HistorialCancelacionViaje,
    ReservaViaje,
    TrayectoGeografico,
    Viaje,
)


class PruebasComandoPoblarDatosDemo(TestCase):
    """Valida seguridad de claves, conteos e idempotencia del comando demo."""

    def test_falla_sin_clave_ni_variable_de_entorno(self) -> None:
        """Lanza CommandError si no se provee clave ni variable de entorno."""
        entorno_limpio = {
            k: v
            for k, v in os.environ.items()
            if k != VARIABLE_ENTORNO_CLAVE
        }
        with patch.dict(os.environ, entorno_limpio, clear=True):
            with self.assertRaises(CommandError):
                call_command('poblar_datos_demo')

    def test_falla_con_clave_demasiado_corta(self) -> None:
        """Lanza CommandError si la clave tiene menos de 8 caracteres."""
        with self.assertRaises(CommandError):
            call_command('poblar_datos_demo', clave='corta')

    def test_crea_escenario_ampliado_con_variable_entorno(self) -> None:
        """Verifica los 100 usuarios, 11 trayectos, 45 activos y 116 hist."""
        salida = io.StringIO()
        clave_prueba = os.urandom(8).hex()

        with patch.dict(
            os.environ, {VARIABLE_ENTORNO_CLAVE: clave_prueba}, clear=False
        ):
            call_command('poblar_datos_demo', stdout=salida)

        usuarios_demo = Usuario.objects.filter(
            username__startswith=PREFIJO_DEMO
        )
        self.assertEqual(usuarios_demo.count(), TOTAL_USUARIOS_DEMO)
        self.assertEqual(usuarios_demo.count(), 100)
        self.assertTrue(
            Usuario.objects.get(username='demo_admin').check_password(
                clave_prueba
            )
        )
        self.assertEqual(
            usuarios_demo.filter(es_conductor=True).count(),
            TOTAL_CONDUCTORES_DEMO,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero'
            ).count(),
            TOTAL_PASAJEROS_DEMO,
        )
        self.assertEqual(
            usuarios_demo.filter(
                es_conductor=True, sede=SEDE_CONCEPCION
            ).count(),
            19,
        )
        self.assertEqual(
            usuarios_demo.filter(
                es_conductor=True, sede=SEDE_SAN_PEDRO
            ).count(),
            3,
        )
        self.assertEqual(
            usuarios_demo.filter(
                es_conductor=True, sede=SEDE_TEMUCO
            ).count(),
            4,
        )
        self.assertEqual(
            usuarios_demo.filter(
                es_conductor=True, sede=SEDE_CHILLAN
            ).count(),
            2,
        )
        self.assertEqual(
            usuarios_demo.filter(
                es_conductor=True, sede=SEDE_LOS_ANGELES
            ).count(),
            2,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero',
                sede=SEDE_CONCEPCION,
            ).count(),
            46,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero',
                sede=SEDE_SAN_PEDRO,
            ).count(),
            7,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero',
                sede=SEDE_TEMUCO,
            ).count(),
            7,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero',
                sede=SEDE_CHILLAN,
            ).count(),
            5,
        )
        self.assertEqual(
            usuarios_demo.filter(
                username__startswith='demo_pasajero',
                sede=SEDE_LOS_ANGELES,
            ).count(),
            4,
        )

        for uname in ('demo_pasajero9', 'demo_pasajero10'):
            pas_limpio = Usuario.objects.get(username=uname)
            self.assertEqual(
                ReservaViaje.objects.filter(pasajero=pas_limpio).count(), 0
            )

        self.assertEqual(
            TrayectoGeografico.objects.filter(activo=True).count(), 11
        )
        self.assertEqual(
            TrayectoGeografico.objects.filter(
                comuna_origen='Concepción', activo=True
            ).count(),
            8,
        )

        viajes_demo = Viaje.objects.filter(
            conductor__username__startswith=PREFIJO_DEMO
        )
        viajes_activos = viajes_demo.filter(activo=True)
        self.assertEqual(viajes_activos.count(), 45)

        programados = viajes_activos.filter(estado=Viaje.ESTADO_PROGRAMADO)
        self.assertEqual(programados.count(), 38)
        self.assertGreaterEqual(programados.filter(cupos=1).count(), 5)
        self.assertEqual(
            viajes_activos.filter(estado=Viaje.ESTADO_INICIADO).count(), 4
        )
        self.assertEqual(
            viajes_activos.filter(estado=Viaje.ESTADO_EN_VIAJE).count(), 3
        )

        viajes_historicos = viajes_demo.filter(activo=False)
        self.assertEqual(viajes_historicos.count(), 116)

        terminados = viajes_historicos.filter(estado=Viaje.ESTADO_TERMINADO)
        self.assertEqual(terminados.count(), 96)
        for sede_activa in (
            SEDE_CONCEPCION,
            SEDE_SAN_PEDRO,
            SEDE_TEMUCO,
            SEDE_CHILLAN,
            SEDE_LOS_ANGELES,
        ):
            self.assertGreaterEqual(
                terminados.filter(conductor__sede=sede_activa).count(), 6
            )

        cancelados = viajes_historicos.filter(estado=Viaje.ESTADO_CANCELADO)
        self.assertEqual(cancelados.count(), 14)
        historiales_canc = HistorialCancelacionViaje.objects.filter(
            viaje__in=cancelados
        )
        self.assertEqual(historiales_canc.count(), 14)
        self.assertEqual(
            historiales_canc.filter(penalizacion_aplicada=True).count(), 7
        )
        self.assertEqual(
            historiales_canc.filter(penalizacion_aplicada=False).count(), 7
        )

        no_realizados = viajes_historicos.filter(
            estado=Viaje.ESTADO_NO_REALIZADO
        )
        self.assertEqual(no_realizados.count(), 6)

        retrasos = RegistroEventoViaje.objects.filter(
            viaje__in=terminados,
            tipo_evento=RegistroEventoViaje.EVENTO_RETRASO,
        )
        self.assertGreaterEqual(retrasos.count(), 15)

        alertas_demo = Alerta.objects.filter(usuario__in=usuarios_demo)
        self.assertEqual(alertas_demo.count(), 100)
        self.assertTrue(alertas_demo.filter(leida=False).exists())
        self.assertTrue(alertas_demo.filter(leida=True).exists())

        self.assertGreaterEqual(
            EvaluacionUsuario.objects.filter(viaje__in=terminados).count(),
            400,
        )
        self.assertEqual(
            Recompensa.objects.filter(
                nombre__startswith=PREFIJO_RECOMPENSA_DEMO, activa=True
            ).count(),
            2,
        )
        self.assertEqual(
            OtorgamientoRecompensa.objects.filter(
                recompensa__nombre__startswith=PREFIJO_RECOMPENSA_DEMO
            ).count(),
            10,
        )
        self.assertIn('Escenario demo poblado exitosamente', salida.getvalue())
        self.assertIn('100 usuarios', salida.getvalue())

    def test_idempotencia_y_bandera_reiniciar_preserva_usuarios_reales(
        self,
    ) -> None:
        """Ejecutar dos veces no duplica datos y --reiniciar respeta otros."""
        usuario_real = crear_usuario(
            username='estudiante_real',
            email='estudiante.real@inacapmail.cl',
        )
        clave_prueba = os.urandom(8).hex()

        call_command(
            'poblar_datos_demo',
            clave=clave_prueba,
            stdout=io.StringIO(),
        )
        conteo_usuarios = Usuario.objects.filter(
            username__startswith=PREFIJO_DEMO
        ).count()
        conteo_viajes = Viaje.objects.filter(
            conductor__username__startswith=PREFIJO_DEMO
        ).count()
        conteo_alertas = Alerta.objects.filter(
            usuario__username__startswith=PREFIJO_DEMO
        ).count()
        conteo_otorgamientos = OtorgamientoRecompensa.objects.filter(
            recompensa__nombre__startswith=PREFIJO_RECOMPENSA_DEMO
        ).count()

        call_command(
            'poblar_datos_demo',
            clave=clave_prueba,
            stdout=io.StringIO(),
        )
        self.assertEqual(
            Usuario.objects.filter(username__startswith=PREFIJO_DEMO).count(),
            conteo_usuarios,
        )
        self.assertEqual(
            Viaje.objects.filter(
                conductor__username__startswith=PREFIJO_DEMO
            ).count(),
            conteo_viajes,
        )
        self.assertEqual(
            Alerta.objects.filter(
                usuario__username__startswith=PREFIJO_DEMO
            ).count(),
            conteo_alertas,
        )
        self.assertEqual(
            OtorgamientoRecompensa.objects.filter(
                recompensa__nombre__startswith=PREFIJO_RECOMPENSA_DEMO
            ).count(),
            conteo_otorgamientos,
        )

        salida_reinicio = io.StringIO()
        call_command(
            'poblar_datos_demo',
            clave=clave_prueba,
            reiniciar=True,
            stdout=salida_reinicio,
        )
        self.assertIn(
            'Registros previos con prefijo demo_ eliminados.',
            salida_reinicio.getvalue(),
        )
        self.assertTrue(
            Usuario.objects.filter(pk=usuario_real.pk).exists()
        )
        self.assertEqual(
            Viaje.objects.filter(
                conductor__username__startswith=PREFIJO_DEMO
            ).count(),
            conteo_viajes,
        )
