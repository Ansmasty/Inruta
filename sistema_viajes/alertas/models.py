from django.db import models


class Alerta(models.Model):
    """Notificacion vinculada opcionalmente a un usuario y un viaje."""

    usuario = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.CASCADE,
        related_name='alertas',
    )
    titulo = models.CharField(max_length=100)
    mensaje = models.TextField()
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)
    viaje = models.ForeignKey(
        'usuarios.Viaje',
        on_delete=models.CASCADE,
        related_name='alertas',
        null=True,
        blank=True,
    )
    tipo = models.CharField(
        max_length=50,
        choices=[
            ('nuevo_viaje', 'Nuevo Viaje'),
            ('solicitud_reserva', 'Nueva Solicitud de Reserva'),
            ('reserva_aceptada', 'Solicitud de Reserva Aceptada'),
            ('reserva_rechazada', 'Solicitud de Reserva Rechazada'),
            ('viaje_modificado', 'Viaje Modificado'),
            ('viaje_iniciado', 'Viaje Iniciado'),
            ('viaje_en_viaje', 'Viaje En Camino'),
            ('viaje_terminado', 'Viaje Terminado'),
            ('viaje_activado', 'Viaje Activado'),
            ('viaje_cancelado', 'Viaje Cancelado'),
            ('cupo_liberado', 'Cupo Liberado'),
            ('pasajero_descendido', 'Pasajero Descendido'),
            ('llegada_confirmada', 'Llegada Confirmada'),
            ('viaje_desactivado', 'Viaje Desactivado'),
            ('cupo_reservado', 'Cupo Reservado'),
            ('sistema', 'Alerta del Sistema'),
        ],
    )
    PRIORIDADES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('urgente', 'Urgente'),
    ]
    prioridad = models.CharField(
        max_length=10,
        choices=PRIORIDADES,
        default='media',
    )
    enlace_accion = models.CharField(
        max_length=255,
        blank=True,
        default='',
    )
    hash_deduplicacion = models.CharField(
        max_length=64,
        blank=True,
        null=True,
    )

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_alerta'
        verbose_name = 'alerta'
        verbose_name_plural = 'alertas'
        ordering = ['-fecha_creacion']
        indexes = [
            models.Index(
                fields=['usuario', 'leida'],
                name='alerta_usuario_leida_idx',
            ),
            models.Index(
                fields=['usuario', 'hash_deduplicacion'],
                name='alerta_usuario_hash_idx',
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'hash_deduplicacion'],
                name='alerta_usuario_hash_unico',
            ),
        ]
