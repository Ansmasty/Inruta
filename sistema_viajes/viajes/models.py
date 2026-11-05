from django.db import models
from django.utils import timezone

from .validadores import validar_cupos, validar_fecha_viaje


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
        app_label = 'usuarios'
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


class Viaje(models.Model):
    """Viaje publicado por un conductor y reservado por pasajeros.

    Conserva 'origen' y 'destino' como puntos operativos textuales de
    encuentro y llegada, complementados de forma opcional por 'trayecto'
    (TrayectoGeografico) para calculos interurbanos y metricas ESG. La
    capacidad total se infiere de la suma de cupos disponibles y reservas
    activas sin redundancia columnar.
    """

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
    origen = models.CharField(max_length=255)
    destino = models.CharField(max_length=255)
    hora = models.TimeField()
    cupos = models.IntegerField(validators=[validar_cupos])
    conductor = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.CASCADE,
        related_name='viajes_conducidos',
    )
    trayecto = models.ForeignKey(
        TrayectoGeografico,
        on_delete=models.PROTECT,
        related_name='viajes',
        null=True,
        blank=True,
    )
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'usuarios'
        db_table = 'usuarios_viaje'
        verbose_name = 'viaje'
        verbose_name_plural = 'viajes'
        indexes = [
            models.Index(fields=['creado_en']),
            models.Index(
                fields=['conductor', 'estado'],
                name='viaje_conductor_estado_idx',
            ),
            models.Index(
                fields=['activo', 'fecha'],
                name='viaje_activo_fecha_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cupos__gte=0),
                name='viaje_cupos_no_negativos',
            ),
        ]

    # Metodo clean para validar fecha y cupos del viaje.
    def clean(self):
        super().clean()

        if self.fecha:
            validar_fecha_viaje(self.fecha)
        if self._state.adding and self.cupos is not None:
            validar_cupos(self.cupos)

    def save(self, *args, **kwargs):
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


class HistorialCancelacionViaje(models.Model):
    """Auditoria detallada de cancelaciones de viajes o reservas."""

    viaje = models.ForeignKey(
        Viaje,
        on_delete=models.CASCADE,
        related_name='historial_cancelaciones',
    )
    actor = models.ForeignKey(
        'usuarios.Usuario',
        on_delete=models.SET_NULL,
        null=True,
        related_name='cancelaciones_realizadas',
    )
    es_conductor = models.BooleanField(default=False)
    fecha_cancelacion = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=255)
    detalles = models.TextField(blank=True)
    estado_anterior = models.CharField(max_length=20)
    penalizacion_aplicada = models.BooleanField(default=False)
    tiempo_anticipacion_minutos = models.IntegerField(default=0)

    class Meta:
        app_label = 'usuarios'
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

    ESTADOS_ACTIVOS: tuple[str, ...] = (
        Estado.PENDIENTE,
        Estado.RESERVADO,
        Estado.A_BORDO,
    )
    ESTADOS_CONFIRMADOS: tuple[str, ...] = (
        Estado.RESERVADO,
        Estado.A_BORDO,
        Estado.DESCENDIDO,
        Estado.CONFIRMADO,
    )

    viaje = models.ForeignKey(
        Viaje,
        on_delete=models.CASCADE,
        related_name='reservas_detalle',
    )
    pasajero = models.ForeignKey(
        'usuarios.Usuario',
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
        app_label = 'usuarios'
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
                name='reserva_viaje_pasajero_unica',
            ),
        ]
