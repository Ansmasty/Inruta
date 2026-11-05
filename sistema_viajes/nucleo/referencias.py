"""Generacion de referencias anonimizadas de usuario mediante HMAC-SHA256."""
from __future__ import annotations

import hashlib
import hmac

from django.conf import settings


def crear_referencia_usuario(usuario_id: int | None) -> str:
    """Genera una referencia estable que no revela el ID interno."""
    if usuario_id is None:
        return ''
    resumen_hash = hmac.new(
        settings.SECRET_KEY.encode('utf-8'),
        str(usuario_id).encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()[:12].upper()
    return f'USR-{resumen_hash}'
