"""Configuracion de Django para ejecucion de pruebas automatizadas.

Hereda de local.py y utiliza MD5PasswordHasher para acelerar create_user.
"""
import copy
from typing import Any

from .local import *  # noqa: F401, F403
from .local import LOGGING as _LOCAL_LOGGING

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# Pruebas automatizadas: conexion directa sin proxies confiables
NUMERO_PROXIES_CONFIABLES = 0


# Silencia errores esperados durante las pruebas automatizadas sin afectar
# la captura explicita con self.assertLogs().
LOGGING: dict[str, Any] = copy.deepcopy(_LOCAL_LOGGING)
LOGGING['loggers']['usuarios']['level'] = 'CRITICAL'
LOGGING['loggers']['django.request']['level'] = 'CRITICAL'
