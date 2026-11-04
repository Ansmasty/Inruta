document.addEventListener('DOMContentLoaded', () => {
    const contenedorConfig = document.getElementById('config-viaje-activo');
    if (!contenedorConfig) return;

    const CSRF_TOKEN = contenedorConfig.dataset.csrf;
    const VIAJE_ID = contenedorConfig.dataset.viajeId;
    const ORIGEN = contenedorConfig.dataset.origen;
    const DESTINO = contenedorConfig.dataset.destino;
    const URL_DESTINOS = contenedorConfig.dataset.urlDestinos;
    const URL_ELIMINAR_VIAJE = contenedorConfig.dataset.urlEliminarViaje;

    // 1. Inicialización del Mapa Leaflet
    const mapa = L.map('mapa-viaje').setView([-36.7942, -73.0645], 12);
    L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 18,
    referrerPolicy: 'no-referrer-when-downgrade'
    }).addTo(mapa);

    /* Opcional ya que este no genera bloqueos
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
        attribution: 'Tiles &copy; Esri &mdash; InRuta',
        maxZoom: 18
    }).addTo(mapa);
    */

    // Marcador Origen
    L.marker([-36.7942, -73.0645]).addTo(mapa)
        .bindPopup(crearContenidoPopup('Origen:', ORIGEN))
        .openPopup();

    // Marcador Destino
    L.marker([-36.8270, -73.0503]).addTo(mapa)
        .bindPopup(crearContenidoPopup('Destino:', DESTINO));

    // Función auxiliar para llamadas AJAX con SweetAlert2
    async function ejecutarAccion(url, confirmTitle, confirmText, icon = 'question') {
        const confirmacion = await Swal.fire({
            title: confirmTitle,
            text: confirmText,
            icon: icon,
            showCancelButton: true,
            confirmButtonColor: '#198754',
            cancelButtonColor: '#6c757d',
            confirmButtonText: 'Sí, continuar',
            cancelButtonText: 'Cancelar'
        });

        if (!confirmacion.isConfirmed) return;

        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': CSRF_TOKEN,
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            const data = await response.json();

            if (data.success) {
                await Swal.fire({
                    title: '¡Operación Exitosa!',
                    text: data.message,
                    icon: 'success',
                    confirmButtonColor: '#198754'
                });
                window.location.reload();
            } else {
                Swal.fire('Error', data.message || 'No fue posible completar la acción.', 'error');
            }
        } catch (err) {
            Swal.fire('Error de Conexión', 'Hubo un problema de comunicación con el servidor.', 'error');
        }
    }

    // Control: Iniciar Viaje (En Sede)
    const btnIniciar = document.getElementById('btn-iniciar');
    if (btnIniciar) {
        btnIniciar.addEventListener('click', () => {
            ejecutarAccion(
                `/viaje/${VIAJE_ID}/iniciar/`,
                '¿Iniciar viaje en sede?',
                'Se notificará a tus pasajeros que ya estás en el punto de encuentro / estacionamiento.'
            );
        });
    }

    // Control: Salir a Ruta
    const btnPartir = document.getElementById('btn-partir');
    if (btnPartir) {
        btnPartir.addEventListener('click', () => {
            ejecutarAccion(
                `/viaje/${VIAJE_ID}/partir/`,
                '¿Salir en ruta?',
                'Se notificará a los pasajeros que el vehículo va en viaje hacia el destino.'
            );
        });
    }

    // Control: Finalizar Viaje
    const btnTerminar = document.getElementById('btn-terminar');
    if (btnTerminar) {
        btnTerminar.addEventListener('click', () => {
            ejecutarAccion(
                `/viaje/${VIAJE_ID}/terminar/`,
                '¿Finalizar este viaje?',
                'Se dará por concluido el trayecto y se registrará la llegada a destino.',
                'warning'
            );
        });
    }

    // Control: Marcar Descenso Individual de Pasajero
    document.querySelectorAll('.btn-marcar-descenso').forEach(btn => {
        btn.addEventListener('click', () => {
            const pasajeroId = btn.dataset.pasajeroId;
            const nombre = btn.dataset.nombre;
            ejecutarAccion(
                `/viaje/${VIAJE_ID}/descenso/${pasajeroId}/`,
                '¿Registrar bajada?',
                `¿Confirmas que ${nombre} ya se bajó del vehículo? Se le solicitará confirmación en su pantalla.`
            );
        });
    });

    // Control: Formulario Cancelar Viaje
    const formCancelar = document.getElementById('form-cancelar-viaje');
    if (formCancelar) {
        formCancelar.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(formCancelar);

            try {
                const response = await fetch(URL_ELIMINAR_VIAJE, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': CSRF_TOKEN,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: formData
                });
                const data = await response.json();

                if (data.success) {
                    await Swal.fire({
                        title: 'Viaje Cancelado',
                        text: data.message,
                        icon: 'warning',
                        confirmButtonColor: '#dc3545'
                    });
                    window.location.href = URL_DESTINOS;
                } else {
                    Swal.fire('Error', data.message || 'No fue posible cancelar el viaje.', 'error');
                }
            } catch (err) {
                Swal.fire('Error de Conexión', 'Hubo un problema al procesar la cancelación.', 'error');
            }
        });
    }

    // Aceptar Solicitud de Pasajero
    document.querySelectorAll('.btn-aceptar-solicitud').forEach(btn => {
        btn.addEventListener('click', () => {
            const pasajeroId = btn.dataset.pasajeroId;
            const nombre = btn.dataset.nombre || 'el pasajero';
            const urlAceptar = (
                btn.dataset.urlAceptar
                || `/viaje/${VIAJE_ID}/solicitud/${pasajeroId}/aceptar/`
            );
            ejecutarAccion(
                urlAceptar,
                `¿Aceptar a ${nombre}?`,
                'El pasajero será añadido al viaje y se habilitarán los datos de contacto.',
                'question'
            );
        });
    });

    // Rechazar Solicitud de Pasajero
    document.querySelectorAll('.btn-rechazar-solicitud').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            e.preventDefault();
            const pasajeroId = btn.dataset.pasajeroId;
            const nombre = btn.dataset.nombre || 'el pasajero';
            const urlRechazar = (
                btn.dataset.urlRechazar
                || `/viaje/${VIAJE_ID}/solicitud/${pasajeroId}/rechazar/`
            );

            const confirmacion = await Swal.fire({
                title: `¿Rechazar solicitud de ${nombre}?`,
                text: 'Indica o confirma el motivo del rechazo para notificar al estudiante:',
                input: 'text',
                inputValue: 'Cupo no disponible',
                inputPlaceholder: 'Motivo del rechazo',
                icon: 'warning',
                showCancelButton: true,
                confirmButtonColor: '#dc3545',
                cancelButtonColor: '#6c757d',
                confirmButtonText: 'Sí, rechazar solicitud',
                cancelButtonText: 'Cancelar',
                inputValidator: (value) => {
                    if (!value || !value.trim()) {
                        return 'Debes ingresar un motivo para el rechazo.';
                    }
                    return null;
                }
            });

            if (!confirmacion.isConfirmed) return;

            const motivo = (confirmacion.value || 'Cupo no disponible').trim();
            const formData = new FormData();
            formData.append('motivo', motivo);

            try {
                const response = await fetch(urlRechazar, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': CSRF_TOKEN,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: formData
                });
                const data = await response.json();

                if (data.success) {
                    await Swal.fire({
                        title: '¡Solicitud Rechazada!',
                        text: data.message || `Has rechazado la solicitud de ${nombre}.`,
                        icon: 'success',
                        confirmButtonColor: '#198754'
                    });
                    window.location.reload();
                } else {
                    Swal.fire('Error', data.message || 'No fue posible rechazar la solicitud.', 'error');
                }
            } catch (err) {
                Swal.fire('Error de Conexión', 'Hubo un problema de comunicación con el servidor.', 'error');
            }
        });
    });
});