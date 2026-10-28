"""
Settings package para InRuta.
Permite compatibilidad total con llamadas a `sistema_viajes.settings`
despachando dinámicamente según la variable de entorno `DJANGO_ENV` o `ENVIRONMENT`.
"""
from decouple import config

ENVIRONMENT = config(
    'DJANGO_ENV',
    default=config('ENVIRONMENT', default='local')
).strip().lower()

if ENVIRONMENT in ('prod', 'produccion', 'production'):
    from .produccion import *  # noqa: F401, F403
else:
    from .local import *  # noqa: F401, F403

