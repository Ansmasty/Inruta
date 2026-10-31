from django.conf import settings
from django.db import models


class DefinicionMetrica(models.Model):
    """Catalogo versionado de formulas y fuentes de metricas."""

    PERIODICIDAD_DIARIA = 'diaria'
    PERIODICIDAD_SEMANAL = 'semanal'
    PERIODICIDAD_MENSUAL = 'mensual'
    PERIODICIDAD_TRIMESTRAL = 'trimestral'
    PERIODICIDAD_ANUAL = 'anual'

    PERIODICIDADES = [
        (PERIODICIDAD_DIARIA, 'Diaria'),
        (PERIODICIDAD_SEMANAL, 'Semanal'),
        (PERIODICIDAD_MENSUAL, 'Mensual'),
        (PERIODICIDAD_TRIMESTRAL, 'Trimestral'),
        (PERIODICIDAD_ANUAL, 'Anual'),
    ]

    codigo = models.CharField(max_length=100)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    formula = models.TextField()
    fuente_datos = models.CharField(max_length=255)
    zona_horaria = models.CharField(max_length=64, default=settings.TIME_ZONE)
    periodicidad = models.CharField(max_length=20, choices=PERIODICIDADES)
    unidad = models.CharField(max_length=50)
    version = models.PositiveIntegerField(default=1)
    activa = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_definicion_metrica'
        verbose_name = 'definicion de metrica'
        verbose_name_plural = 'definiciones de metricas'
        ordering = ['codigo', '-version']
        constraints = [
            models.UniqueConstraint(
                fields=['codigo', 'version'],
                name='definicion_metrica_codigo_version_unico',
            ),
        ]
        indexes = [
            models.Index(fields=['codigo', 'activa']),
            models.Index(fields=['periodicidad', 'activa']),
        ]


class HistorialExportacion(models.Model):
    """Registro de cada reporte institucional generado por un administrador."""

    FORMATO_CSV = 'csv'
    FORMATO_PDF = 'pdf'
    ESTADO_COMPLETADA = 'completada'
    ESTADO_FALLIDA = 'fallida'

    FORMATOS = [
        (FORMATO_CSV, 'CSV'),
        (FORMATO_PDF, 'PDF'),
    ]
    ESTADOS = [
        (ESTADO_COMPLETADA, 'Completada'),
        (ESTADO_FALLIDA, 'Fallida'),
    ]

    administrador = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        related_name='exportaciones_realizadas',
        null=True,
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    periodo_desde = models.DateField(null=True, blank=True)
    periodo_hasta = models.DateField(null=True, blank=True)
    filtros = models.JSONField(default=dict)
    formato = models.CharField(max_length=10, choices=FORMATOS)
    proposito = models.CharField(max_length=255)
    cantidad_registros = models.PositiveIntegerField(default=0)
    nombre_archivo = models.CharField(max_length=255, blank=True)
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default=ESTADO_COMPLETADA,
    )

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_historial_exportacion'
        verbose_name = 'historial de exportacion'
        verbose_name_plural = 'historiales de exportaciones'
        ordering = ['-creado_en']
        indexes = [
            models.Index(fields=['administrador', 'creado_en']),
            models.Index(fields=['formato', 'creado_en']),
        ]
