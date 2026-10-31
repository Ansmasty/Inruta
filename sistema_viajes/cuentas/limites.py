from __future__ import annotations

from django.core.cache import cache

LIMITE_INTENTOS_USUARIO: int = 5
LIMITE_INTENTOS_IP: int = 30
VENTANA_LIMITES_SEGUNDOS: int = 15 * 60


def _clave_limite_ip(accion: str, ip: str) -> str:
    """Construye la clave de cache para limites por direccion IP."""
    return f'ratelimit:{accion}:ip:{ip}'


def _clave_limite_identificador(accion: str, identificador: str) -> str:
    """Construye la clave de cache para limites por usuario o correo."""
    limpio = identificador.strip().lower()
    return f'ratelimit:{accion}:id:{limpio}'


def supera_limite(
    accion: str, ip: str, identificador: str | None = None
) -> bool:
    """Comprueba si se superan los limites de tasa en la ventana (D2)."""
    if ip:
        intentos_ip = cache.get(_clave_limite_ip(accion, ip), 0)
        if intentos_ip >= LIMITE_INTENTOS_IP:
            return True

    if identificador:
        intentos_id = cache.get(
            _clave_limite_identificador(accion, identificador), 0
        )
        if intentos_id >= LIMITE_INTENTOS_USUARIO:
            return True

    return False


def _incrementar_contador_cache(clave: str, timeout: int) -> None:
    """Incrementa un contador en cache preservando el timeout."""
    if not cache.add(clave, 1, timeout=timeout):
        try:
            cache.incr(clave)
        except ValueError:
            cache.set(clave, 1, timeout=timeout)


def registrar_intento_limite(
    accion: str, ip: str, identificador: str | None = None
) -> None:
    """Registra un intento en cache para la IP e identificador (C8/C9)."""
    if ip:
        _incrementar_contador_cache(
            _clave_limite_ip(accion, ip),
            VENTANA_LIMITES_SEGUNDOS,
        )
    if identificador:
        _incrementar_contador_cache(
            _clave_limite_identificador(accion, identificador),
            VENTANA_LIMITES_SEGUNDOS,
        )


def limpiar_intentos_limite(
    accion: str, identificador: str | None = None
) -> None:
    """Limpia el contador de intentos del identificador tras exito."""
    if identificador:
        cache.delete(_clave_limite_identificador(accion, identificador))

