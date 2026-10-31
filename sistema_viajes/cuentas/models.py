from typing import Any

from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario de InRuta con informacion academica y de movilidad."""

    username = models.CharField(max_length=255, unique=True)
    nombre_completo = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    carrera = models.CharField(max_length=255)
    sede = models.CharField(max_length=255)
    patente = models.CharField(max_length=255, null=True, blank=True)
    vehiculo = models.CharField(max_length=255, null=True, blank=True)
    telefono = models.CharField(max_length=255, null=True, blank=True)
    es_conductor = models.BooleanField(default=False)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_usuario'
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Normaliza email y sincroniza condicion de conductor."""
        if self.email:
            self.email = self.email.strip().lower()
        if bool((self.patente or '').strip() or (self.vehiculo or '').strip()):
            self.es_conductor = True
        super().save(*args, **kwargs)


class TokenUsuario(models.Model):
    """Token de activacion o recuperacion asociado a un usuario."""

    TIPO_ACTIVACION = 'activacion'
    TIPO_RECUPERACION = 'recuperacion'
    TIPOS = [
        (TIPO_ACTIVACION, 'Activacion de cuenta'),
        (TIPO_RECUPERACION, 'Recuperacion de contrasena'),
    ]

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='tokens_seguridad',
    )
    token = models.CharField(max_length=64, unique=True)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    creado = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField()
    usado = models.BooleanField(default=False)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_token_usuario'
        verbose_name = 'token de usuario'
        verbose_name_plural = 'tokens de usuario'
        indexes = [
            models.Index(fields=['token', 'tipo', 'usado']),
        ]


class Sede(models.Model):
    """Catalogo institucional de sedes activas."""

    nombre = models.CharField(max_length=150, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_sede'
        verbose_name = 'sede'
        verbose_name_plural = 'sedes'
        ordering = ['nombre']

    def __str__(self) -> str:
        return str(self.nombre)


class Carrera(models.Model):
    """Catalogo institucional de carreras academicas activas."""

    nombre = models.CharField(max_length=150, unique=True)
    activa = models.BooleanField(default=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_carrera'
        verbose_name = 'carrera'
        verbose_name_plural = 'carreras'
        ordering = ['nombre']

    def __str__(self) -> str:
        return str(self.nombre)

