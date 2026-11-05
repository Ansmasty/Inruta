from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class EvaluacionUsuario(models.Model):
    """Evaluacion unica de un usuario por otro participante de un viaje."""

    evaluador = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='evaluaciones_realizadas',
        null=True,
    )
    evaluado = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='evaluaciones_recibidas',
        null=True,
    )
    viaje = models.ForeignKey(
        'usuarios.Viaje',
        on_delete=models.SET_NULL,
        related_name='evaluaciones',
        null=True,
    )
    puntuacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_evaluacion_usuario'
        verbose_name = 'evaluacion de usuario'
        verbose_name_plural = 'evaluaciones de usuarios'
        ordering = ['-creado_en']
        constraints = [
            models.UniqueConstraint(
                fields=['evaluador', 'evaluado', 'viaje'],
                name='evaluacion_usuario_viaje_unica',
            ),
            models.CheckConstraint(
                condition=~models.Q(evaluador=models.F('evaluado')),
                name='evaluacion_no_autoasignada',
            ),
        ]
        permissions = [
            (
                'consultar_ranking',
                'Puede consultar el ranking de colaboradores',
            ),
        ]
        indexes = [
            models.Index(fields=['evaluado', 'creado_en']),
            models.Index(fields=['viaje', 'creado_en']),
        ]


class Recompensa(models.Model):
    """Beneficio comercial con reglas de vigencia y elegibilidad."""

    nombre = models.CharField(max_length=150)
    socio_comercial = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    beneficio = models.TextField()
    vigente_desde = models.DateField()
    vigente_hasta = models.DateField(null=True, blank=True)
    reputacion_minima = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    viajes_completados_minimos = models.PositiveIntegerField(default=0)
    evaluaciones_minimas = models.PositiveIntegerField(default=0)
    activa = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_recompensa'
        verbose_name = 'recompensa'
        verbose_name_plural = 'recompensas'
        ordering = ['vigente_hasta', 'nombre']
        permissions = [
            ('administrar_recompensas', 'Puede administrar recompensas'),
        ]
        indexes = [
            models.Index(fields=['activa', 'vigente_desde', 'vigente_hasta']),
        ]


class OtorgamientoRecompensa(models.Model):
    """Asignacion auditable de una recompensa a un usuario elegible."""

    ESTADO_OTORGADA = 'otorgada'
    ESTADO_UTILIZADA = 'utilizada'
    ESTADO_EXPIRADA = 'expirada'

    ESTADOS = [
        (ESTADO_OTORGADA, 'Otorgada'),
        (ESTADO_UTILIZADA, 'Utilizada'),
        (ESTADO_EXPIRADA, 'Expirada'),
    ]

    recompensa = models.ForeignKey(
        Recompensa,
        on_delete=models.PROTECT,
        related_name='otorgamientos',
    )
    usuario = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='recompensas_recibidas',
        null=True,
    )
    otorgada_en = models.DateTimeField(auto_now_add=True)
    expira_en = models.DateTimeField(null=True, blank=True)
    puntuacion_ranking = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
    )
    viajes_completados = models.PositiveIntegerField(default=0)
    evaluaciones_validas = models.PositiveIntegerField(default=0)
    estado = models.CharField(
        max_length=15,
        choices=ESTADOS,
        default=ESTADO_OTORGADA,
    )

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_otorgamiento_recompensa'
        verbose_name = 'otorgamiento de recompensa'
        verbose_name_plural = 'otorgamientos de recompensas'
        constraints = [
            models.UniqueConstraint(
                fields=['recompensa', 'usuario'],
                name='recompensa_usuario_unica',
            ),
        ]
        permissions = [
            ('otorgar_recompensas', 'Puede otorgar recompensas'),
        ]
        indexes = [
            models.Index(fields=['usuario', 'estado']),
            models.Index(fields=['recompensa', 'estado']),
        ]
