// @ts-check
/**
 * Control de acciones para pasajeros en su panel principal
 * (cancelación interactiva de solicitudes pendientes y reservas confirmadas).
 */
import { peticionPost } from '../nucleo/http.js';
import { obtenerTokenCsrf } from '../nucleo/csrf.js';

/**
 * Inicializa la captura de eventos para la cancelacion de reservas del pasajero.
 * @returns {void}
 */
export function inicializarCancelacionPasajero() {
    document.querySelectorAll('.btn-cancelar-reserva').forEach((boton) => {
        boton.addEventListener('click', async (evento) => {
            evento.preventDefault();

            /** @type {HTMLButtonElement} */
            const elementoBoton = /** @type {HTMLButtonElement} */ (boton);
            /** @type {HTMLFormElement|null} */
            const formAsociado = elementoBoton.closest('form');

            const urlDestino = (
                elementoBoton.dataset.url
                || (formAsociado ? formAsociado.action : '')
            );

            if (!urlDestino) {
                return;
            }

            const tokenCsrf = (
                obtenerTokenCsrf()
                || (formAsociado
                    ? /** @type {HTMLInputElement|null} */ (
                        formAsociado.querySelector(
                            'input[name="csrfmiddlewaretoken"]'
                        )
                    )?.value
                    : '')
            );

            const motivoDefecto = (
                elementoBoton.dataset.motivoDefecto
                || 'Cancelación voluntaria por el pasajero'
            );

            // @ts-ignore
            if (window.Swal && typeof window.Swal.fire === 'function') {
                // @ts-ignore
                const confirmacion = await window.Swal.fire({
                    title: '¿Cancelar tu reserva?',
                    text: (
                        'Liberarás tu cupo en este vehículo. Si el viaje '
                        + 'ya inició o está próximo a iniciar, '
                        + 'podría aplicar una penalización.'
                    ),
                    icon: 'warning',
                    input: 'text',
                    inputPlaceholder: 'Motivo de la cancelación (opcional)',
                    showCancelButton: true,
                    confirmButtonColor: '#dc3545',
                    cancelButtonColor: '#6c757d',
                    confirmButtonText: 'Sí, cancelar',
                    cancelButtonText: 'Volver',
                });

                if (!confirmacion.isConfirmed) {
                    return;
                }

                const motivoIngresado = (
                    typeof confirmacion.value === 'string'
                    && confirmacion.value.trim()
                ) ? confirmacion.value.trim() : motivoDefecto;

                await ejecutarCancelacion(
                    urlDestino,
                    motivoIngresado,
                    tokenCsrf,
                    formAsociado
                );
            } else if (window.confirm('¿Estás seguro de cancelar tu reserva?')) {
                await ejecutarCancelacion(
                    urlDestino,
                    motivoDefecto,
                    tokenCsrf,
                    formAsociado
                );
            }
        });
    });

    document.querySelectorAll('.form-cancelar-reserva').forEach((form) => {
        form.addEventListener('submit', (evento) => {
            evento.preventDefault();
            const boton = form.querySelector('.btn-cancelar-reserva');
            if (boton instanceof HTMLElement) {
                boton.click();
            }
        });
    });
}

/**
 * Ejecuta la peticion POST para cancelar la reserva y muestra el modal resultante.
 * @param {string} url
 * @param {string} motivo
 * @param {string} tokenCsrf
 * @param {HTMLFormElement|null} formAsociado
 * @returns {Promise<void>}
 */
async function ejecutarCancelacion(url, motivo, tokenCsrf, formAsociado) {
    try {
        const formData = new FormData(formAsociado || undefined);
        formData.set('motivo', motivo);
        if (tokenCsrf && !formData.has('csrfmiddlewaretoken')) {
            formData.append('csrfmiddlewaretoken', tokenCsrf);
        }

        const respuesta = await peticionPost(url, formData);
        /** @type {any} */
        let datos = {};
        try {
            datos = await respuesta.json();
        } catch {
            datos = {};
        }

        if (respuesta.ok && datos.success) {
            // @ts-ignore
            if (window.Swal && typeof window.Swal.fire === 'function') {
                if (datos.penalizado) {
                    // @ts-ignore
                    await window.Swal.fire({
                        title: 'Penalización aplicada',
                        text: (
                            datos.message
                            || 'Tu reserva fue cancelada con penalización.'
                        ),
                        icon: 'warning',
                        confirmButtonColor: '#ffc107',
                    });
                } else {
                    // @ts-ignore
                    await window.Swal.fire({
                        title: 'Reserva cancelada',
                        text: (
                            datos.message
                            || 'Tu reserva fue cancelada exitosamente.'
                        ),
                        icon: 'success',
                        confirmButtonColor: '#198754',
                    });
                }
            }
            window.location.reload();
        } else {
            const mensajeError = (
                datos.message
                || 'No fue posible cancelar la reserva.'
            );
            // @ts-ignore
            if (window.Swal && typeof window.Swal.fire === 'function') {
                // @ts-ignore
                window.Swal.fire('Error', mensajeError, 'error');
            } else {
                window.alert(mensajeError);
            }
        }
    } catch {
        const mensajeFallo = (
            'Hubo un problema de conexión con el servidor al '
            + 'intentar cancelar la reserva.'
        );
        // @ts-ignore
        if (window.Swal && typeof window.Swal.fire === 'function') {
            // @ts-ignore
            window.Swal.fire('Error', mensajeFallo, 'error');
        } else {
            window.alert(mensajeFallo);
        }
    }
}

if (document.readyState === 'loading') {
    document.addEventListener(
        'DOMContentLoaded',
        inicializarCancelacionPasajero
    );
} else {
    inicializarCancelacionPasajero();
}

