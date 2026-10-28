from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone
from django.core.exceptions import ValidationError
from .validators import validar_cupos, validar_fecha_viaje

#Modelos que funcionan como tablas en la base de datos	

#Modelo Usuario que hereda de AbstractUser, clase de Django que contiene los campos de un usuario
class Usuario(AbstractUser):
    """Usuario de InRuta con informacion academica y de movilidad."""

    username = models.CharField(max_length=255, unique=True)
    nombre_completo = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    carrera = models.CharField(max_length=255)
    sede = models.CharField(max_length=255)
    password = models.CharField(max_length=255)
    patente = models.CharField(max_length=255, null=True, blank=True)
    vehiculo = models.CharField(max_length=255, null=True, blank=True)
    telefono = models.CharField(max_length=255, null=True, blank=True)

    groups = models.ManyToManyField(
        'auth.Group',
        related_name='usuario_set',
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups'
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='usuario_set',
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions'
    )

    class Meta:
        db_table = 'usuarios_usuario'
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'


class TokenUsuario(models.Model):
    """Token de activacion o recuperacion asociado a un usuario."""

    TIPO_ACTIVACION = 'activacion'
    TIPO_RECUPERACION = 'recuperacion'
    TIPOS = [
        (TIPO_ACTIVACION, 'Activacion de cuenta'),
        (TIPO_RECUPERACION, 'Recuperacion de contrasena'),
    ]

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='tokens_seguridad')
    token = models.CharField(max_length=64, unique=True)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    creado = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField()
    usado = models.BooleanField(default=False)

    class Meta:
        db_table = 'usuarios_token_usuario'
        verbose_name = 'token de usuario'
        verbose_name_plural = 'tokens de usuario'
        indexes = [
            models.Index(fields=['token', 'tipo', 'usado']),
        ]

#Modelo Viaje que contiene los campos de un viaje
class Viaje(models.Model):
    """Viaje publicado por un conductor y reservado por pasajeros."""
    #Estados de viaje - Modificado el 11/10/2026
    ESTADO_PROGRAMADO = 'programado'
    ESTADO_INICIADO = 'iniciado'
    ESTADO_EN_VIAJE = 'en_viaje'
    ESTADO_TERMINADO = 'terminado'
    ESTADO_CANCELADO = 'cancelado'
    ESTADO_NO_REALIZADO = 'no_realizado'

    ESTADOS_VIAJE = [
        (ESTADO_PROGRAMADO, 'Programado'),
        (ESTADO_INICIADO, 'Iniciado (En punto de encuentro)'),
        (ESTADO_EN_VIAJE, 'En viaje (En ruta)'),
        (ESTADO_TERMINADO, 'Terminado'),
        (ESTADO_CANCELADO, 'Cancelado'),
        (ESTADO_NO_REALIZADO, 'No realizado'),
    ]
    fecha = models.DateField(default=timezone.localdate, null=True, blank=True)
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS_VIAJE,
        default=ESTADO_PROGRAMADO,
        db_index=True,
    )
    iniciado_en = models.DateTimeField(null=True, blank=True)
    en_viaje_en = models.DateTimeField(null=True, blank=True)
    terminado_en = models.DateTimeField(null=True, blank=True)
    cancelado_en = models.DateTimeField(null=True, blank=True)
    motivo_cancelacion = models.TextField(null=True, blank=True)
    #Campos de viaje anteriores a la implmentación de Estados
    origen = models.CharField(max_length=255)
    destino = models.CharField(max_length=255)
    hora = models.TimeField()
    cupos = models.IntegerField(validators=[validar_cupos])
    conductor = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='viajes_conducidos',
    )
    pasajeros = models.ManyToManyField(
        Usuario,
        through='ReservaViaje',
        through_fields=('viaje', 'pasajero'),
        related_name='viajes_como_pasajero',
        blank=True,
    )
    trayecto = models.ForeignKey(
        'TrayectoGeografico',
        on_delete=models.PROTECT,
        related_name='viajes',
        null=True,
        blank=True,
    )
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'usuarios_viaje'
        verbose_name = 'viaje'
        verbose_name_plural = 'viajes'
        indexes = [
            models.Index(fields=['creado_en']),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(cupos__gte=0),
                name='viaje_cupos_no_negativos',
            ),
        ]

    # Metodo clean para validar fecha y hora de viaje,
    # y sincronizar la hora con salida_desde si es necesario.
    def clean(self):
        super().clean()

        # 1. Validar que la fecha no sea en el pasado
        if self.fecha:
            validar_fecha_viaje(self.fecha)
        if self._state.adding and self.cupos is not None:
            validar_cupos(self.cupos)

    # El campo 'activo' es derivado y se sincroniza a partir de 'estado'.
    # No debe asignarse directamente; solo se conserva por compatibilidad.
    def save(self, *args, **kwargs):
        # Sincronizacion automatica de compatibilidad hacia atras:
        # Si el estado es terminado, cancelado o no_realizado,
        # marcamos activo=False.
        estados_inactivos = (
            self.ESTADO_TERMINADO,
            self.ESTADO_CANCELADO,
            self.ESTADO_NO_REALIZADO,
        )
        if self.estado in estados_inactivos:
            self.activo = False
        else:
            self.activo = True

        super().save(*args, **kwargs)


class TrayectoGeografico(models.Model):
    """Catalogo geografico y de parametros ESG para un trayecto."""

    comuna_origen = models.CharField(max_length=120)
    comuna_destino = models.CharField(max_length=120)
    distancia_km = models.DecimalField(max_digits=8, decimal_places=2)
    coordenadas_origen = models.JSONField(default=dict, blank=True)
    coordenadas_destino = models.JSONField(default=dict, blank=True)
    costo_combustible_km = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=0,
    )
    factor_co2_kg_km = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=0.192,
    )
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = 'usuarios_trayecto_geografico'
        verbose_name = 'trayecto geografico'
        verbose_name_plural = 'trayectos geograficos'
        constraints = [
            models.UniqueConstraint(
                fields=['comuna_origen', 'comuna_destino'],
                name='trayecto_comunas_unico',
            ),
        ]
        indexes = [
            models.Index(fields=['comuna_origen', 'activo']),
            models.Index(fields=['comuna_destino', 'activo']),
        ]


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
        Viaje,
        on_delete=models.SET_NULL,
        related_name='eventos_trazabilidad',
        null=True,
        blank=True,
    )
    usuario_actor = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        related_name='eventos_realizados',
        null=True,
        blank=True,
    )
    usuario_afectado = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        related_name='eventos_afectado',
        null=True,
        blank=True,
    )
    tipo_evento = models.CharField(max_length=30, choices=TIPOS_EVENTO)
    ocurrido_en = models.DateTimeField(auto_now_add=True)
    detalles = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = 'usuarios_registro_evento_viaje'
        verbose_name = 'registro de evento de viaje'
        verbose_name_plural = 'registros de eventos de viaje'
        ordering = ['-ocurrido_en']
        indexes = [
            models.Index(fields=['viaje', 'ocurrido_en']),
            models.Index(fields=['tipo_evento', 'ocurrido_en']),
            models.Index(fields=['usuario_actor', 'ocurrido_en']),
        ]
class DefinicionMetrica(models.Model):
    """Catalogo versionado de formulas y fuentes para metricas administrativas."""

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
    zona_horaria = models.CharField(max_length=64, default='America/Santiago')
    periodicidad = models.CharField(max_length=20, choices=PERIODICIDADES)
    unidad = models.CharField(max_length=50)
    version = models.PositiveIntegerField(default=1)
    activa = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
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
        Usuario,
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
        db_table = 'usuarios_historial_exportacion'
        verbose_name = 'historial de exportacion'
        verbose_name_plural = 'historiales de exportaciones'
        ordering = ['-creado_en']
        indexes = [
            models.Index(fields=['administrador', 'creado_en']),
            models.Index(fields=['formato', 'creado_en']),
        ]


class EvaluacionUsuario(models.Model):
    """Evaluacion unica de un usuario por otro participante de un viaje."""

    evaluador = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        related_name='evaluaciones_realizadas',
        null=True,
    )
    evaluado = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        related_name='evaluaciones_recibidas',
        null=True,
    )
    viaje = models.ForeignKey(
        Viaje,
        on_delete=models.SET_NULL,
        related_name='evaluaciones',
        null=True,
    )
    puntuacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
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
                check=~models.Q(evaluador=models.F('evaluado')),
                name='evaluacion_no_autoasignada',
            ),
        ]
        permissions = [
            ('consultar_ranking', 'Puede consultar el ranking de colaboradores'),
        ]
        indexes = [
            models.Index(fields=['evaluado', 'creado_en']),
            models.Index(fields=['viaje', 'creado_en']),
        ]


class Recompensa(models.Model):
    """Beneficio de un socio comercial con reglas de vigencia y elegibilidad."""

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
        Usuario,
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
    estado = models.CharField(max_length=15, choices=ESTADOS, default=ESTADO_OTORGADA)

    class Meta:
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


class Alerta(models.Model):
    """Notificacion vinculada opcionalmente a un usuario y un viaje."""

    #Actualizacion para nuevos tipos de alerta el 11/10/2026
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='alertas')
    titulo = models.CharField(max_length=100)
    mensaje = models.TextField()
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)
    viaje = models.ForeignKey(Viaje, on_delete=models.CASCADE, related_name='alertas', null=True, blank=True)
    tipo = models.CharField(max_length=50, choices=[
        ('nuevo_viaje', 'Nuevo Viaje'),
        #Nuevos tipos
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
        #Hasta aqui
        ('viaje_desactivado', 'Viaje Desactivado'),
        ('cupo_reservado', 'Cupo Reservado'),
        ('sistema', 'Alerta del Sistema')
    ])
    PRIORIDADES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('urgente', 'Urgente'),
    ]
    #Nuevos campos como columpans propias
    prioridad = models.CharField(max_length=10, choices=PRIORIDADES, default='media')
    enlace_accion = models.CharField(max_length=255, blank=True, default='')  # URL o identificador de acción asociada
    hash_deduplicacion = models.CharField(max_length=64, blank=True, null=True, db_index=True)  # Para evitar alertas duplicadas
    class Meta:
        db_table = 'usuarios_alerta'
        verbose_name = 'alerta'
        verbose_name_plural = 'alertas'
        ordering = ['-fecha_creacion']


#Modelo para el historial de Cancelación de viajes, que registra los viajes cancelados y sus motivos
class HistorialCancelacionViaje(models.Model):
    """Auditoria detallada de cancelaciones de viajes o reservas."""
    viaje = models.ForeignKey(Viaje, on_delete=models.CASCADE, related_name='historial_cancelaciones')
    actor = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, related_name='cancelaciones_realizadas')
    es_conductor = models.BooleanField(default=False)
    fecha_cancelacion = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=255)
    detalles = models.TextField(blank=True)
    estado_anterior = models.CharField(max_length=20)
    penalizacion_aplicada = models.BooleanField(default=False)
    tiempo_anticipacion_minutos = models.IntegerField(default=0)
    class Meta:
        db_table = 'usuarios_historial_cancelacion_viaje'
        verbose_name = 'historial de cancelacion de viaje'
        verbose_name_plural = 'historial de cancelaciones de viajes'
        ordering = ['-fecha_cancelacion']


class ReservaViaje(models.Model):
    """Reserva de un cupo en un viaje realizada por un pasajero."""

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente de confirmación'
        RESERVADO = 'reservado', 'Reservado / Confirmado'
        A_BORDO = 'a_bordo', 'A bordo'
        DESCENDIDO = 'descendido', 'Descendido / En destino'
        CONFIRMADO = 'confirmado', 'Llegada confirmada por pasajero'
        CANCELADO = 'cancelado', 'Cancelado'
        RECHAZADO = 'rechazado', 'Rechazado por el conductor'

    PENDIENTE = Estado.PENDIENTE
    RESERVADO = Estado.RESERVADO
    A_BORDO = Estado.A_BORDO
    DESCENDIDO = Estado.DESCENDIDO
    CONFIRMADO = Estado.CONFIRMADO
    CANCELADO = Estado.CANCELADO
    RECHAZADO = Estado.RECHAZADO

    ESTADOS = Estado.choices

    viaje = models.ForeignKey(
        Viaje,
        on_delete=models.CASCADE,
        related_name='reservas_detalle',
    )
    pasajero = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='mis_reservas',
    )
    punto_bajada = models.CharField(max_length=255, blank=True, null=True)
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
        db_index=True,
    )
    bajado_en = models.DateTimeField(null=True, blank=True)
    confirmado_en = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'usuarios_reserva_viaje'
        verbose_name = 'reserva de viaje'
        verbose_name_plural = 'reservas de viajes'
        ordering = ['-creado_en']
        indexes = [
            models.Index(
                fields=['viaje', 'estado'],
                name='reserva_viaje_estado_idx',
            ),
            models.Index(
                fields=['pasajero', 'estado'],
                name='reserva_pasajero_estado_idx',
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['viaje', 'pasajero'],
                condition=models.Q(
                    estado__in=['pendiente', 'reservado', 'a_bordo']
                ),
                name='reserva_activa_unica_por_usuario',
            ),
        ]
