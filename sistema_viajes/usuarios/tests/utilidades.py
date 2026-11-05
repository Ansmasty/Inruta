"""Funciones auxiliares tipadas para construir datos de prueba en InRuta."""
from datetime import date, time
from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.http import HttpResponse
from django.test import Client
from django.utils import timezone

from ..models import ReservaViaje, Usuario, Viaje

CLAVE_PRUEBA_POR_DEFECTO: str = 'clave-segura-123'
CABECERA_AJAX: dict[str, str] = {'HTTP_X_REQUESTED_WITH': 'XMLHttpRequest'}


def crear_usuario(
    username: str = 'usuario_prueba',
    password: str = CLAVE_PRUEBA_POR_DEFECTO,
    nombre_completo: str = 'Usuario de Prueba',
    email: str | None = None,
    carrera: str = 'Ingenieria en Informatica',
    sede: str = 'Concepción-Talcahuano',
    **campos_extra: Any,
) -> Usuario:
    """Crea y persiste un usuario de prueba con valores por defecto."""
    correo = email if email is not None else f'{username}@inacapmail.cl'
    modelo_usuario = get_user_model()
    return modelo_usuario.objects.create_user(
        username=username,
        password=password,
        nombre_completo=nombre_completo,
        email=correo,
        carrera=carrera,
        sede=sede,
        **campos_extra,
    )


def crear_conductor(
    username: str = 'conductor_prueba',
    password: str = CLAVE_PRUEBA_POR_DEFECTO,
    nombre_completo: str = 'Conductor de Prueba',
    email: str | None = None,
    carrera: str = 'Ingenieria en Informatica',
    sede: str = 'Concepción-Talcahuano',
    patente: str = 'ABCD12',
    vehiculo: str = 'Sedan Gris',
    telefono: str = '+56911112222',
    **campos_extra: Any,
) -> Usuario:
    """Crea y persiste un usuario con datos de vehiculo para conducir."""
    return crear_usuario(
        username=username,
        password=password,
        nombre_completo=nombre_completo,
        email=email,
        carrera=carrera,
        sede=sede,
        patente=patente,
        vehiculo=vehiculo,
        telefono=telefono,
        **campos_extra,
    )


def crear_viaje(
    conductor: Usuario,
    origen: str = 'Estacionamiento Principal',
    destino: str = 'San Pedro de la Paz',
    hora: str | time = '08:30',
    cupos: int = 3,
    fecha: date | None = None,
    estado: str = Viaje.ESTADO_PROGRAMADO,
    **campos_extra: Any,
) -> Viaje:
    """Crea y persiste un viaje de prueba asociado al conductor."""
    fecha_viaje = fecha if fecha is not None else timezone.localdate()
    return Viaje.objects.create(
        conductor=conductor,
        origen=origen,
        destino=destino,
        hora=hora,
        cupos=cupos,
        fecha=fecha_viaje,
        estado=estado,
        **campos_extra,
    )


def crear_reserva(
    viaje: Viaje,
    pasajero: Usuario,
    estado: str = ReservaViaje.Estado.PENDIENTE,
    punto_bajada: str | None = None,
    **campos_extra: Any,
) -> ReservaViaje:
    """Crea y persiste una reserva de viaje directamente en base de datos."""
    return ReservaViaje.objects.create(
        viaje=viaje,
        pasajero=pasajero,
        estado=estado,
        punto_bajada=punto_bajada or viaje.destino,
        **campos_extra,
    )


def iniciar_sesion_cliente(
    cliente: Client,
    usuario: Usuario,
    password: str = CLAVE_PRUEBA_POR_DEFECTO,
) -> bool:
    """Autentica al usuario en el cliente de pruebas de Django."""
    return cliente.login(username=usuario.username, password=password)


def extraer_mensajes_respuesta(
    respuesta: HttpResponse,
) -> list[tuple[str, str]]:
    """Consume y retorna el ultimo mensaje (tags, message) de la respuesta."""
    peticion = respuesta.wsgi_request
    mensajes = [(m.tags, str(m.message)) for m in get_messages(peticion)]
    return mensajes[-1:]
