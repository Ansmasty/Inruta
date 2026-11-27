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
                    tokenCsrf || '',
                    formAsociado
                );
            } else if (window.confirm('¿Estás seguro de cancelar tu reserva?')) {
                await ejecutarCancelacion(
                    urlDestino,
                    motivoDefecto,
                    tokenCsrf || '',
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

/**
 * Controla el revelado temporal (5 segundos) de la patente en la card
 * con un límite estricto de máximo 2 visualizaciones.
 * @returns {void}
 */
export function inicializarReveladoPatente() {
    const MAX_VISTAS = 2;
    const DURACION_MS = 5000;

    document.querySelectorAll('.btn-revelar-patente').forEach((boton) => {
        /** @type {HTMLButtonElement} */
        const btn = /** @type {HTMLButtonElement} */ (boton);
        const targetId = btn.dataset.target || '';
        const badge = document.getElementById(targetId);
        if (!badge) {
            return;
        }

        const patenteReal = badge.dataset.patenteReal || '';
        const patenteOfuscada = badge.dataset.patenteOfuscada || '•• •• ••';
        let vistasUsadas = 0;
        let visible = false;
        /** @type {number|null} */
        let temporizador = null;

        const ocultarPatente = () => {
            if (temporizador !== null) {
                window.clearTimeout(temporizador);
                temporizador = null;
            }
            visible = false;
            badge.textContent = patenteOfuscada;
            const restantes = MAX_VISTAS - vistasUsadas;

            if (restantes <= 0) {
                btn.disabled = true;
                btn.classList.replace('btn-secondary', 'btn-outline-secondary');
                btn.innerHTML = "<i class='bx bx-lock-alt'></i> <small>(0)</small>";
                btn.title = 'Límite de visualización alcanzado (2/2)';
            } else {
                btn.classList.replace('btn-secondary', 'btn-outline-secondary');
                btn.innerHTML = `<i class='bx bx-show'></i> <small>(${restantes})</small>`;
            }
        };

        btn.addEventListener('click', () => {
            if (visible) {
                ocultarPatente();
                return;
            }

            if (vistasUsadas >= MAX_VISTAS) {
                return;
            }

            vistasUsadas += 1;
            visible = true;
            const restantes = MAX_VISTAS - vistasUsadas;

            badge.textContent = patenteReal;
            btn.classList.replace('btn-outline-secondary', 'btn-secondary');
            btn.innerHTML = `<i class='bx bx-hide'></i> <small>(${restantes})</small>`;

            temporizador = window.setTimeout(() => {
                ocultarPatente();
            }, DURACION_MS);
        });
    });
}

/**
 * Evita spam de peticiones en el buscador: bloquea busquedas vacias,
 * repetidas o multiples pulsaciones de Enter y limita a 25 caracteres.
 * @returns {void}
 */
export function inicializarBuscadorAntiSpam() {
    const form = /** @type {HTMLFormElement|null} */ (
        document.getElementById('form-buscador-viajes')
        || document.querySelector('.buscador-pasajero-form')
    );
    const input = /** @type {HTMLInputElement|null} */ (
        document.getElementById('search')
    );
    const btnReset = /** @type {HTMLButtonElement|null} */ (
        document.getElementById('boton-reset')
    );
    const btnBuscar = /** @type {HTMLButtonElement|null} */ (
        document.getElementById('boton-buscar')
        || (form ? form.querySelector('button[type="submit"]') : null)
    );

    if (!form || !input) {
        return;
    }

    const busquedaInicial = (input.dataset.busquedaActual || '').trim().toLowerCase();
    let enviando = false;

    const actualizarEstadoBoton = () => {
        if (input.value.length > 25) {
            input.value = input.value.slice(0, 25);
        }
        const textoActual = input.value.trim().toLowerCase();
        if (btnBuscar) {
            btnBuscar.disabled = (
                enviando
                || textoActual.length === 0
                || textoActual === busquedaInicial
            );
        }
    };

    actualizarEstadoBoton();

    input.addEventListener('input', actualizarEstadoBoton);

    input.addEventListener('keydown', (evento) => {
        if (evento.key === 'Enter') {
            const textoActual = input.value.trim().toLowerCase();
            if (enviando || textoActual.length === 0 || textoActual === busquedaInicial) {
                evento.preventDefault();
            }
        }
    });

    form.addEventListener('submit', (evento) => {
        const limpio = input.value.trim().slice(0, 25);
        input.value = limpio;
        if (enviando || limpio.length === 0 || limpio.toLowerCase() === busquedaInicial) {
            evento.preventDefault();
            return;
        }
        enviando = true;
        if (btnBuscar) {
            btnBuscar.disabled = true;
        }
    });

    if (btnReset) {
        btnReset.addEventListener('click', (evento) => {
            evento.preventDefault();
            input.value = '';
            if (busquedaInicial.length > 0 && !enviando) {
                enviando = true;
                window.location.href = form.action || window.location.pathname;
            } else {
                actualizarEstadoBoton();
                input.focus();
            }
        });
    }
}

function inicializarPanelPasajero() {
    inicializarBuscadorAntiSpam();
    inicializarCancelacionPasajero();
    inicializarReveladoPatente();
}

if (document.readyState === 'loading') {
    document.addEventListener(
        'DOMContentLoaded',
        inicializarPanelPasajero
    );
} else {
    inicializarPanelPasajero();
}