"""Pruebas de caracterizacion para vistas administrativas (3.3)."""
from django.core import signing
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from ..models import OtorgamientoRecompensa
from .datos_panel import construir_escenario_panel
from .utilidades import (
    CLAVE_PRUEBA_POR_DEFECTO,
    iniciar_sesion_cliente,
)


class PruebasCaracterizacionVistasAdministracion(TestCase):
    """Congela permisos (admin_required), codigos y contexto de admin."""

    @classmethod
    def setUpTestData(cls) -> None:
        """Puebla el escenario determinista una sola vez."""
        cache.clear()
        cls.escenario = construir_escenario_panel()

    def setUp(self) -> None:
        """Limpia la cache antes de cada prueba para aislamiento."""
        cache.clear()

    def test_permisos_admin_required_anonimo_y_no_staff(self) -> None:
        """Usuarios anonimos o sin is_staff redirigen a admin_login."""
        rutas_get = (
            'administracion_panel',
            'administracion_previsualizar_reporte',
            'administracion_exportar_reporte',
            'administracion_historial_exportaciones',
            'administracion_ranking',
        )
        url_login_admin = reverse('administracion_iniciar_sesion')

        # 1. Anonimo
        self.client.logout()
        for nombre in rutas_get:
            with self.subTest(ruta=nombre, usuario='anonimo'):
                resp = self.client.get(reverse(nombre))
                self.assertEqual(resp.status_code, 302)
                self.assertIn(url_login_admin, resp.url)

        url_asignar = reverse('administracion_asignar_recompensa')
        resp_post_anon = self.client.post(url_asignar)
        self.assertEqual(resp_post_anon.status_code, 302)
        self.assertIn(url_login_admin, resp_post_anon.url)

        # 2. Usuario regular autenticado (is_staff=False)
        iniciar_sesion_cliente(
            self.client, self.escenario.conductor_concepcion
        )
        for nombre in rutas_get:
            with self.subTest(ruta=nombre, usuario='no_staff'):
                resp = self.client.get(reverse(nombre))
                self.assertEqual(resp.status_code, 302)
                self.assertIn(url_login_admin, resp.url)

    def test_admin_login_get_post_y_redireccion_si_ya_autenticado(
        self,
    ) -> None:
        """Caracteriza admin_login: fallo, no staff, exito y ya logueado."""
        url = reverse('administracion_iniciar_sesion')
        self.client.logout()

        # Credenciales invalidas -> 200 con mensaje de error
        resp_inv = self.client.post(
            url, {'username': 'admin_panel', 'password': 'mal'}
        )
        self.assertEqual(resp_inv.status_code, 200)
        self.assertEqual(
            resp_inv.context['error'],
            'Credenciales invalidas o cuenta sin permisos administrativos.',
        )

        # Usuario valido pero sin is_staff -> 200 con error
        resp_no_staff = self.client.post(
            url,
            {
                'username': self.escenario.pasajero_1.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
            },
        )
        self.assertEqual(resp_no_staff.status_code, 200)
        self.assertEqual(
            resp_no_staff.context['error'],
            'Credenciales invalidas o cuenta sin permisos administrativos.',
        )

        # Staff valido -> 302 a admin_dashboard
        resp_ok = self.client.post(
            url,
            {
                'username': self.escenario.administrador.username,
                'password': CLAVE_PRUEBA_POR_DEFECTO,
            },
        )
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('administracion_panel'))

        # Si ya esta autenticado como staff, GET a admin_login redirige
        resp_ya_auth = self.client.get(url)
        self.assertEqual(resp_ya_auth.status_code, 302)
        self.assertEqual(resp_ya_auth.url, reverse('administracion_panel'))

    def test_admin_dashboard_y_preview_exito_y_errores_400(self) -> None:
        """Verifica contexto de dashboard y preview junto con errores 400."""
        iniciar_sesion_cliente(self.client, self.escenario.administrador)

        resp_dash = self.client.get(
            reverse('administracion_panel'),
            {'fecha_desde': '2026-10-05', 'fecha_hasta': '2026-10-06'},
        )
        self.assertEqual(resp_dash.status_code, 200)
        self.assertIn('dashboard', resp_dash.context)
        self.assertIn('impacto_institucional', resp_dash.context)
        self.assertEqual(
            resp_dash.context['filtros']['fecha_desde'], '2026-10-05'
        )
        self.assertEqual(
            list(resp_dash.context['sedes']),
            ['Concepción-Talcahuano', 'Temuco'],
        )

        # Fecha invalida devuelve 400 con mensaje exacto
        resp_dash_400 = self.client.get(
            reverse('administracion_panel'), {'fecha_desde': 'fecha-mala'}
        )
        self.assertEqual(resp_dash_400.status_code, 400)
        self.assertEqual(
            resp_dash_400.context['error'], 'Fecha invalida: fecha_desde.'
        )

        # admin_report_preview exitoso y con error 400
        resp_prev = self.client.get(
            reverse('administracion_previsualizar_reporte'),
            {'fecha_desde': '2026-10-05', 'sede': 'Temuco'},
        )
        self.assertEqual(resp_prev.status_code, 200)
        self.assertEqual(
            resp_prev.context['preview']['cantidad_registros'], 3
        )
        self.assertEqual(
            resp_prev.context['export_url'],
            reverse('administracion_exportar_reporte')
        )

        resp_prev_400 = self.client.get(
            reverse('administracion_previsualizar_reporte'),
            {'rol': 'invalido'}
        )
        self.assertEqual(resp_prev_400.status_code, 400)
        self.assertEqual(
            resp_prev_400.context['error'],
            'El rol debe ser conductor o pasajero.',
        )

    def test_admin_dashboard_y_sedes_caching(self) -> None:
        """Verifica cache de sedes (24h) y de metricas de panel (5min) (D1)."""
        from unittest.mock import patch
        from django.core.cache import cache

        cache.clear()
        iniciar_sesion_cliente(self.client, self.escenario.administrador)

        # 1. Sedes en cache
        self.assertIsNone(cache.get('catalogo_sedes_usuarios'))
        resp = self.client.get(
            reverse('administracion_panel'),
            {'sede': 'Temuco'},
        )
        self.assertEqual(resp.status_code, 200)
        sedes_cacheadas = cache.get('catalogo_sedes_usuarios')
        self.assertIsNotNone(sedes_cacheadas)
        self.assertIn('Temuco', sedes_cacheadas)

        # 2. Metricas en cache: segunda llamada no ejecuta ServicioPanel
        with patch(
            'administracion.vistas.ServicioPanel.obtener_metricas'
        ) as mock_metricas:
            resp2 = self.client.get(
                reverse('administracion_panel'),
                {'sede': 'Temuco'},
            )
            self.assertEqual(resp2.status_code, 200)
            mock_metricas.assert_not_called()

    def test_admin_report_export_y_history(self) -> None:
        """Verifica exportacion, validacion de proposito e historial."""
        iniciar_sesion_cliente(self.client, self.escenario.administrador)
        url_export = reverse('administracion_exportar_reporte')

        # Sin proposito -> 400
        resp_sin_prop = self.client.get(url_export, {'formato': 'csv'})
        self.assertEqual(resp_sin_prop.status_code, 400)
        self.assertEqual(
            resp_sin_prop.content.decode('utf-8'),
            'El proposito es obligatorio y debe tener hasta 255 caracteres.',
        )

        # Con proposito y formato valido -> 200 CSV
        resp_csv = self.client.get(
            url_export,
            {
                'formato': 'csv',
                'proposito': 'Revision mensual',
                'sede': 'Temuco',
            },
        )
        self.assertEqual(resp_csv.status_code, 200)
        self.assertEqual(
            resp_csv['Content-Type'], 'text/csv; charset=utf-8'
        )
        self.assertTrue(len(resp_csv.getvalue()) > 0)

        # Historial de exportaciones contiene el registro recien creado
        url_hist = reverse('administracion_historial_exportaciones')
        resp_hist = self.client.get(url_hist)
        self.assertEqual(resp_hist.status_code, 200)
        self.assertEqual(resp_hist.context['exportaciones'].count(), 1)

    def test_admin_ranking_y_admin_assign_reward(self) -> None:
        """Verifica admin_ranking y todas las ramas de admin_assign_reward."""
        iniciar_sesion_cliente(self.client, self.escenario.administrador)
        resp_rank = self.client.get(reverse('administracion_ranking'))
        self.assertEqual(resp_rank.status_code, 200)
        self.assertEqual(len(resp_rank.context['ranking']), 2)
        self.assertEqual(resp_rank.context['min_evaluaciones'], 3)

        url_assign = reverse('administracion_asignar_recompensa')
        token_conductor = signing.dumps(
            self.escenario.conductor_concepcion.id,
            salt='inruta-ranking-user',
        )
        token_pasajero_1 = signing.dumps(
            self.escenario.pasajero_1.id,
            salt='inruta-ranking-user',
        )

        # 1. Staff sin permiso 'usuarios.otorgar_recompensas' -> 403
        resp_403_perm = self.client.post(
            url_assign,
            {
                'usuario_token': token_conductor,
                'recompensa_id': self.escenario.recompensa_activa.id,
            },
        )
        self.assertEqual(resp_403_perm.status_code, 403)
        self.assertEqual(
            resp_403_perm.content.decode('utf-8'),
            'No tienes permiso para otorgar recompensas.',
        )

        # 2. Superadministrador con token corrupto -> 400
        iniciar_sesion_cliente(
            self.client, self.escenario.superadministrador
        )
        resp_400 = self.client.post(
            url_assign,
            {
                'usuario_token': 'token-corrupto',
                'recompensa_id': self.escenario.recompensa_activa.id,
            },
        )
        self.assertEqual(resp_400.status_code, 400)
        self.assertEqual(
            resp_400.content.decode('utf-8'),
            'La recompensa o el usuario no son validos.',
        )

        # 3. Candidato que no alcanza reputacion_minima (pasajero_1 tiene 4.00
        # y la recompensa exige 4.50) -> 403
        resp_no_elegible = self.client.post(
            url_assign,
            {
                'usuario_token': token_pasajero_1,
                'recompensa_id': self.escenario.recompensa_activa.id,
            },
        )
        self.assertEqual(resp_no_elegible.status_code, 403)
        self.assertEqual(
            resp_no_elegible.content.decode('utf-8'),
            'El usuario ya no cumple los criterios de elegibilidad.',
        )

        # 4. Asignacion exitosa al conductor (reputacion 4.75) -> 302
        resp_ok = self.client.post(
            url_assign,
            {
                'usuario_token': token_conductor,
                'recompensa_id': self.escenario.recompensa_activa.id,
            },
        )
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(resp_ok.url, reverse('administracion_ranking'))
        otorgamiento = OtorgamientoRecompensa.objects.get(
            recompensa=self.escenario.recompensa_activa,
            usuario=self.escenario.conductor_concepcion,
        )
        self.assertEqual(otorgamiento.viajes_completados, 3)
        self.assertEqual(otorgamiento.evaluaciones_validas, 4)
