"""Configuracion de Django para ejecucion de pruebas automatizadas.

Hereda de local.py y utiliza MD5PasswordHasher para acelerar create_user.
"""
from .local import *  # noqa: F401, F403

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]
