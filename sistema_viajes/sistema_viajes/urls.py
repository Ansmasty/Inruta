from django.contrib import admin
from django.urls import include, path

from cuentas import vistas as vistas_cuentas

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('cuentas.urls')),
    path('', include('viajes.urls')),
    path('', include('alertas.urls')),
    path('', include('administracion.urls')),
    # Pagina de error 404 personalizada (siempre al final)
    path(
        '<path:ruta_inexistente>',
        vistas_cuentas.pagina_no_encontrada,
        name='pagina_no_encontrada',
    ),
]

handler404 = 'cuentas.vistas.pagina_no_encontrada'
