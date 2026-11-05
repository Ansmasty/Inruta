// @ts-check
/**
 * Control de acciones sobre viajes para conductores (eliminacion y modificacion).
 */
import { peticionPost } from '../nucleo/http.js';
import { obtenerTokenCsrf } from '../nucleo/csrf.js';

/**
 * Inicializa las acciones de eliminacion y modificacion de viajes creados.
 * @returns {void}
 */
export function inicializarDestinosConductor() {
    document.querySelectorAll('.btn-eliminar').forEach((boton) => {
        boton.addEventListener('click', function(evento) {
            evento.preventDefault();
            const viajeId = this.getAttribute('data-viaje-id') || '';
            /** @type {HTMLFormElement|null} */
            const formAsociado = this.closest('form');
            const urlDestino = (
                this.dataset.urlEliminar
                || (formAsociado ? formAsociado.action : '')
                || (viajeId ? `/eliminar-viaje/${viajeId}/` : '')
            );

            if (!urlDestino) {
                return;
            }

            const tokenCsrf = (
                obtenerTokenCsrf()
                || (formAsociado ? /** @type {HTMLInputElement|null} */ (formAsociado.querySelector('input[name="csrfmiddlewaretoken"]'))?.value : '')
            );

            const ejecutarEliminacion = async () => {
                try {
                    const formData = new FormData(formAsociado || undefined);
                    if (!formData.has('motivo')) {
                        formData.append('motivo', 'Cancelado desde Mis Destinos');
                    }
                    if (tokenCsrf && !formData.has('csrfmiddlewaretoken')) {
                        formData.append('csrfmiddlewaretoken', tokenCsrf);
                    }

                    const respuesta = await peticionPost(urlDestino, formData);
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
                            // @ts-ignore
                            await window.Swal.fire({
                                title: '¡Eliminado!',
                                text: datos.message || 'El viaje ha sido cancelado exitosamente.',
                                icon: 'success',
                                confirmButtonColor: '#198754',
                            });
                        }
                        window.location.reload();
                    } else {
                        const mensajeError = (
                            datos.message
                            || 'No fue posible eliminar el viaje.'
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
                        'Hubo un problema de conexión al intentar '
                        + 'eliminar el viaje.'
                    );
                    // @ts-ignore
                    if (window.Swal && typeof window.Swal.fire === 'function') {
                        // @ts-ignore
                        window.Swal.fire('Error', mensajeFallo, 'error');
                    } else {
                        window.alert(mensajeFallo);
                    }
                }
            };

            // @ts-ignore
            if (window.Swal && typeof window.Swal.fire === 'function') {
                // @ts-ignore
                window.Swal.fire({
                    title: '¿Estás seguro?',
                    text: '¡No podrás revertir esto!',
                    icon: 'warning',
                    showCancelButton: true,
                    confirmButtonColor: '#3085d6',
                    cancelButtonColor: '#d33',
                    confirmButtonText: 'Sí, eliminarlo',
                    cancelButtonText: 'Cancelar',
                }).then((resultado) => {
                    if (resultado.isConfirmed) {
                        ejecutarEliminacion();
                    }
                });
            } else if (window.confirm('¿Estás seguro de eliminar este viaje?')) {
                if (formAsociado) {
                    formAsociado.submit();
                } else {
                    ejecutarEliminacion();
                }
            }
        });
    });

    document.querySelectorAll('.btn-modificar').forEach((boton) => {
        boton.addEventListener('click', function() {
            const viajeId = this.getAttribute('data-viaje-id') || '';
            const urlModificar = (
                this.dataset.urlModificar
                || (viajeId ? `/modificar-viaje/${viajeId}/` : '')
            );
            if (urlModificar) {
                window.location.href = urlModificar;
            }
        });
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarDestinosConductor);
} else {
    inicializarDestinosConductor();
}

