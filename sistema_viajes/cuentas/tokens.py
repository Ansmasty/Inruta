from __future__ import annotations

from datetime import timedelta
import hashlib
import html
import secrets
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone

from cuentas.models import TokenUsuario, Usuario


def _hash_token(token_plano: str) -> str:
    """Calcula el digest SHA-256 en hexadecimal de un token en texto plano."""
    return hashlib.sha256(token_plano.encode('utf-8')).hexdigest()


def generar_token_seguro(
    usuario: Usuario, tipo: str, minutos_validez: int
) -> str:
    TokenUsuario.objects.filter(
        usuario=usuario,
        tipo=tipo,
        usado=False,
    ).update(usado=True)

    while True:
        token_plano = secrets.token_urlsafe(48)
        token_hash = _hash_token(token_plano)
        try:
            TokenUsuario.objects.create(
                usuario=usuario,
                token=token_hash,
                tipo=tipo,
                expira=timezone.now() + timedelta(minutes=minutos_validez),
            )
            return token_plano
        except IntegrityError:
            continue


def obtener_token_valido(
    token_plano: str, tipo: str
) -> TokenUsuario | None:
    token_hash = _hash_token(token_plano)
    return TokenUsuario.objects.filter(
        token=token_hash,
        tipo=tipo,
        usado=False,
        expira__gt=timezone.now(),
    ).first()


def consumir_token_seguro(
    token_plano: str, tipo: str
) -> Usuario | None:
    token_hash = _hash_token(token_plano)
    with transaction.atomic():
        token_usuario = TokenUsuario.objects.select_for_update().filter(
            token=token_hash,
            tipo=tipo,
            usado=False,
            expira__gt=timezone.now(),
        ).first()
        if token_usuario is None:
            return None
        token_usuario.usado = True
        token_usuario.save(update_fields=['usado'])
        return token_usuario.usuario


def enviar_correo_institucional(
    usuario: Usuario, asunto: str, mensaje: str, url_enlace: str
) -> None:
    mensaje_completo = f'{mensaje}\n\nAccede desde este enlace:\n{url_enlace}'
    mensaje_html = (
        f'<p>{html.escape(mensaje)}</p>'
        f'<p><a href="{html.escape(url_enlace, quote=True)}">'
        'Acceder de forma segura</a></p>'
    )
    correo = EmailMultiAlternatives(
        subject=asunto,
        body=mensaje_completo,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[usuario.email],
    )
    correo.attach_alternative(mensaje_html, 'text/html')
    correo.send(fail_silently=False)


def _enviar_enlace_token_institucional(
    request: HttpRequest,
    usuario: Usuario,
    tipo_token: str,
    minutos_validez: int,
    nombre_ruta: str,
    asunto: str,
    mensaje: str,
) -> None:
    """Genera un token seguro, construye su URL absoluta y envia el correo."""
    token_plano = generar_token_seguro(usuario, tipo_token, minutos_validez)
    url_enlace = request.build_absolute_uri(
        reverse(nombre_ruta, args=[token_plano])
    )
    enviar_correo_institucional(usuario, asunto, mensaje, url_enlace)

