"""Pruebas unitarias de modelos para la Fase 1 del modulo M1."""
from __future__ import annotations

import ast
from pathlib import Path

from django.db import IntegrityError, transaction
from django.test import TestCase

import administracion.models as admin_models
import administracion.services as admin_services
import administracion.vistas as admin_vistas
import alertas.models as alertas_models
import alertas.vistas as alertas_vistas
import cuentas.limites as cuentas_limites
import cuentas.models as cuentas_models
import cuentas.tokens as cuentas_tokens
import cuentas.validadores as cuentas_validadores
import cuentas.vistas as cuentas_vistas
import reputacion.models as reputacion_models
import trazabilidad.models as trazabilidad_models
import usuarios.acciones_viaje as usuarios_acciones
import usuarios.models as usuarios_models
import usuarios.services as usuarios_services
import usuarios.servicios_viaje as usuarios_servicios
import usuarios.validators as usuarios_validators
import usuarios.views as usuarios_views
import viajes.acciones as viajes_acciones
import viajes.models as viajes_models
import viajes.servicios as viajes_servicios
import viajes.validadores as viajes_validadores
import viajes.vistas as viajes_vistas
from usuarios.models import Alerta, Carrera, Sede, Usuario, Viaje
from usuarios.tests.utilidades import crear_usuario


class PruebasModelosFase1(TestCase):
    """Verifica los cambios en modelos e invariantes de la Fase 1."""

    def test_viaje_no_posee_atributo_pasajeros(self) -> None:
        """Verifica que el modelo Viaje no posea la relacion pasajeros."""
        self.assertFalse(hasattr(Viaje, 'pasajeros'))
        nombres_campos = {campo.name for campo in Viaje._meta.get_fields()}
        self.assertNotIn('pasajeros', nombres_campos)
        self.assertNotIn('viajes_como_pasajero', nombres_campos)

    def test_usuario_save_normaliza_email_a_minusculas(self) -> None:
        """Verifica que Usuario.save normalice email a minusculas."""
        usuario = Usuario(
            username='usuario_email_test',
            nombre_completo='Usuario Email Test',
            email='   TEST.Email@INACAPMAIL.CL   ',
        )
        usuario.save()
        self.assertEqual(usuario.email, 'test.email@inacapmail.cl')

    def test_usuario_save_activa_es_conductor_con_patente_o_vehiculo(
        self,
    ) -> None:
        """Verifica activacion automatica de es_conductor si hay vehiculo."""
        usuario_sin_vehiculo = Usuario(
            username='user_pasajero_puro',
            nombre_completo='Pasajero Puro',
            email='pasajero@inacapmail.cl',
        )
        usuario_sin_vehiculo.save()
        self.assertFalse(usuario_sin_vehiculo.es_conductor)

        usuario_espacios = Usuario(
            username='user_espacios',
            nombre_completo='Pasajero Espacios',
            email='espacios@inacapmail.cl',
            patente='   ',
            vehiculo='   ',
        )
        usuario_espacios.save()
        self.assertFalse(usuario_espacios.es_conductor)

        usuario_con_patente = Usuario(
            username='user_patente',
            nombre_completo='Conductor Patente',
            email='patente@inacapmail.cl',
            patente='BBCL12',
        )
        usuario_con_patente.save()
        self.assertTrue(usuario_con_patente.es_conductor)

        usuario_con_vehiculo = Usuario(
            username='user_vehiculo',
            nombre_completo='Conductor Vehiculo',
            email='vehiculo@inacapmail.cl',
            vehiculo='Suzuki Swift',
        )
        usuario_con_vehiculo.save()
        self.assertTrue(usuario_con_vehiculo.es_conductor)

    def test_modelos_catalogo_sede_y_carrera(self) -> None:
        """Verifica creacion, __str__ y unicidad en Sede y Carrera."""
        sede = Sede.objects.create(nombre='Sede Santiago Sur')
        self.assertEqual(str(sede), 'Sede Santiago Sur')
        self.assertTrue(sede.activa)

        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Sede.objects.create(nombre='Sede Santiago Sur')

        Carrera.objects.filter(
            nombre__in=[
                'Ingenieria en Informatica',
                'Ingeniería en Informática',
            ]
        ).delete()
        carrera = Carrera.objects.create(nombre='Ingenieria en Informatica')
        self.assertEqual(str(carrera), 'Ingenieria en Informatica')
        self.assertTrue(carrera.activa)

        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Carrera.objects.create(nombre='Ingenieria en Informatica')

    def test_alerta_restriccion_unicidad_hash_deduplicacion(self) -> None:
        """Verifica que Alerta impida duplicados de hash por usuario."""
        usuario = crear_usuario('usuario_alerta_hash')
        Alerta.objects.create(
            usuario=usuario,
            titulo='Alerta 1',
            mensaje='Mensaje 1',
            tipo='sistema',
            hash_deduplicacion='hash_unico_123',
        )

        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Alerta.objects.create(
                    usuario=usuario,
                    titulo='Alerta Duplicada',
                    mensaje='Mensaje Duplicado',
                    tipo='sistema',
                    hash_deduplicacion='hash_unico_123',
                )

        alerta_sin_hash_1 = Alerta.objects.create(
            usuario=usuario,
            titulo='Alerta Sin Hash 1',
            mensaje='Mensaje Sin Hash 1',
            tipo='sistema',
            hash_deduplicacion=None,
        )
        alerta_sin_hash_2 = Alerta.objects.create(
            usuario=usuario,
            titulo='Alerta Sin Hash 2',
            mensaje='Mensaje Sin Hash 2',
            tipo='sistema',
            hash_deduplicacion=None,
        )
        self.assertIsNotNone(alerta_sin_hash_1.id)
        self.assertIsNotNone(alerta_sin_hash_2.id)

    def test_equivalencia_importaciones_modulares_fase3(self) -> None:
        """Verifica equivalencia de identidad (assertIs) con las apps."""
        # 1. Modelos (15 modelos)
        self.assertIs(usuarios_models.Usuario, cuentas_models.Usuario)
        self.assertIs(
            usuarios_models.TokenUsuario,
            cuentas_models.TokenUsuario,
        )
        self.assertIs(usuarios_models.Sede, cuentas_models.Sede)
        self.assertIs(usuarios_models.Carrera, cuentas_models.Carrera)
        self.assertIs(usuarios_models.Viaje, viajes_models.Viaje)
        self.assertIs(
            usuarios_models.TrayectoGeografico,
            viajes_models.TrayectoGeografico,
        )
        self.assertIs(
            usuarios_models.HistorialCancelacionViaje,
            viajes_models.HistorialCancelacionViaje,
        )
        self.assertIs(
            usuarios_models.ReservaViaje,
            viajes_models.ReservaViaje,
        )
        self.assertIs(
            usuarios_models.RegistroEventoViaje,
            trazabilidad_models.RegistroEventoViaje,
        )
        self.assertIs(usuarios_models.Alerta, alertas_models.Alerta)
        self.assertIs(
            usuarios_models.EvaluacionUsuario,
            reputacion_models.EvaluacionUsuario,
        )
        self.assertIs(
            usuarios_models.Recompensa,
            reputacion_models.Recompensa,
        )
        self.assertIs(
            usuarios_models.OtorgamientoRecompensa,
            reputacion_models.OtorgamientoRecompensa,
        )
        self.assertIs(
            usuarios_models.DefinicionMetrica,
            admin_models.DefinicionMetrica,
        )
        self.assertIs(
            usuarios_models.HistorialExportacion,
            admin_models.HistorialExportacion,
        )

        # 2. Validadores
        self.assertIs(
            usuarios_validators.validar_nombre_completo,
            cuentas_validadores.validar_nombre_completo,
        )
        self.assertIs(
            usuarios_validators.validar_cupos,
            viajes_validadores.validar_cupos,
        )
        self.assertIs(
            usuarios_validators.validar_fecha_viaje,
            viajes_validadores.validar_fecha_viaje,
        )
        self.assertIs(
            usuarios_validators.validar_hora_viaje,
            viajes_validadores.validar_hora_viaje,
        )
        self.assertIs(
            usuarios_validators.validar_transicion_estado,
            viajes_validadores.validar_transicion_estado,
        )
        self.assertIs(
            usuarios_validators.calcular_penalizacion_cancelacion,
            viajes_validadores.calcular_penalizacion_cancelacion,
        )

        # 3. Acciones y Servicios
        self.assertIs(
            usuarios_acciones.ejecutar_accion_viaje,
            viajes_acciones.ejecutar_accion_viaje,
        )
        self.assertIs(
            usuarios_servicios.reservar_cupo,
            viajes_servicios.reservar_cupo,
        )
        self.assertIs(
            usuarios_servicios.cancelar_reserva_pasajero,
            viajes_servicios.cancelar_reserva_pasajero,
        )
        self.assertIs(
            usuarios_servicios.rechazar_solicitud_reserva,
            viajes_servicios.rechazar_solicitud_reserva,
        )
        self.assertIs(
            usuarios_servicios.aceptar_solicitud_reserva,
            viajes_servicios.aceptar_solicitud_reserva,
        )

        # 4. Vistas y Utilidades
        self.assertIs(
            usuarios_views.iniciar_sesion,
            cuentas_vistas.iniciar_sesion,
        )
        self.assertIs(
            usuarios_views.registrar_usuario,
            cuentas_vistas.registrar_usuario,
        )
        self.assertIs(
            usuarios_views.registrar_viaje,
            viajes_vistas.registrar_viaje,
        )
        self.assertIs(
            usuarios_views.ver_alertas,
            alertas_vistas.ver_alertas,
        )
        self.assertIs(
            usuarios_views.administracion_panel,
            admin_vistas.administracion_panel,
        )
        self.assertIs(
            usuarios_views.supera_limite,
            cuentas_limites.supera_limite,
        )
        self.assertIs(
            usuarios_views.generar_token_seguro,
            cuentas_tokens.generar_token_seguro,
        )
        self.assertIs(
            usuarios_services.FiltrosPanel,
            admin_services.FiltrosPanel,
        )
        self.assertIs(
            usuarios_services.ServicioPanel,
            admin_services.ServicioPanel,
        )

    def test_alias_en_ingles_eliminados_de_fachadas(self) -> None:
        """Verifica que no queden alias legados en ingles o CamelCase."""
        alias_eliminados = {
            usuarios_views: (
                'InicioDeSesion', 'RegistrarUsuario', 'RegistrarViaje',
                'homeConductor', 'homePasajero', 'admin_dashboard',
                'admin_required', 'vista_login', 'iniciar_viaje_view',
            ),
            usuarios_services: ('FiltrosDashboard', 'ServicioDashboard'),
        }
        for modulo, nombres in alias_eliminados.items():
            for nombre in nombres:
                with self.subTest(modulo=modulo.__name__, nombre=nombre):
                    self.assertFalse(hasattr(modulo, nombre))
                    self.assertNotIn(
                        nombre, getattr(modulo, '__all__', ())
                    )


class PruebasNoInversionDependencias(TestCase):
    """Verifica que los paquetes de dominio no importen desde usuarios."""

    PAQUETES_DOMINIO = (
        'nucleo',
        'cuentas',
        'viajes',
        'alertas',
        'trazabilidad',
        'reputacion',
        'administracion',
    )

    @staticmethod
    def _modulos_importados(arbol: ast.AST) -> list[str]:
        """Devuelve los nombres absolutos importados por un modulo."""
        modulos: list[str] = []
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                modulos.extend(alias.name for alias in nodo.names)
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0:
                modulos.append(nodo.module or '')
        return modulos

    def test_paquetes_de_dominio_no_importan_desde_usuarios(self) -> None:
        """Falla si algun modulo de dominio importa de usuarios.*."""
        raiz = Path(__file__).resolve().parents[2]
        infracciones: list[str] = []
        archivos_revisados = 0
        for paquete in self.PAQUETES_DOMINIO:
            for archivo in sorted((raiz / paquete).rglob('*.py')):
                if 'migrations' in archivo.parts:
                    continue
                archivos_revisados += 1
                arbol = ast.parse(archivo.read_text(encoding='utf-8'))
                for modulo in self._modulos_importados(arbol):
                    if modulo == 'usuarios' or modulo.startswith(
                        'usuarios.'
                    ):
                        infracciones.append(
                            f'{archivo.relative_to(raiz)} importa {modulo}'
                        )
        self.assertGreater(archivos_revisados, 0)
        self.assertEqual(infracciones, [])
