from django.db import models


class RegistroEventoViaje(models.Model):
    """Evento auditable relacionado con el ciclo de vida de un viaje."""

    EVENTO_CREACION = 'creacion'
    EVENTO_MODIFICACION = 'modificacion'
    EVENTO_RESERVA = 'reserva'
    EVENTO_CANCELACION_RESERVA = 'cancelacion_reserva'
    EVENTO_CANCELACION_VIAJE = 'cancelacion_viaje'
    EVENTO_INICIO = 'inicio'
    EVENTO_TERMINO = 'termino'
    EVENTO_RETRASO = 'retraso'
    EVENTO_SANCION = 'sancion'

    TIPOS_EVENTO = [
        (EVENTO_CREACION, 'Creacion de viaje'),
        (EVENTO_MODIFICACION, 'Modificacion de viaje'),
        (EVENTO_RESERVA, 'Reserva de viaje'),
        (EVENTO_CANCELACION_RESERVA, 'Cancelacion de reserva'),
        (EVENTO_CANCELACION_VIAJE, 'Cancelacion de viaje'),
        (EVENTO_INICIO, 'Inicio de viaje'),
        (EVENTO_TERMINO, 'Termino de viaje'),
        (EVENTO_RETRASO, 'Retraso de viaje'),
        (EVENTO_SANCION, 'Sancion'),
    ]

    viaje = models.ForeignKey(
        'usuarios.Viaje',
        on_delete=models.SET_NULL,
        related_name='eventos_trazabilidad',
        null=True,
        blank=True,
    )
    usuario_actor = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='eventos_realizados',
        null=True,
        blank=True,
    )
    usuario_afectado = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='eventos_afectado',
        null=True,
        blank=True,
    )
    tipo_evento = models.CharField(max_length=30, choices=TIPOS_EVENTO)
    ocurrido_en = models.DateTimeField(auto_now_add=True)
    detalles = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_registro_evento_viaje'
        verbose_name = 'registro de evento de viaje'
        verbose_name_plural = 'registros de eventos de viaje'
        ordering = ['-ocurrido_en']
        indexes = [
            models.Index(fields=['viaje', 'ocurrido_en']),
            models.Index(fields=['tipo_evento', 'ocurrido_en']),
            models.Index(fields=['usuario_actor', 'ocurrido_en']),
        ]
