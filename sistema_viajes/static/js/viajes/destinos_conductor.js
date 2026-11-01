/**
 * Control de acciones sobre viajes para conductores (eliminacion y modificacion).
 */

/**
 * Inicializa las acciones de eliminacion y modificacion de viajes creados.
 */
export function inicializarDestinosConductor() {
    document.querySelectorAll('.btn-eliminar').forEach((boton) => {
        boton.addEventListener('click', function() {
            const viajeId = this.getAttribute('data-viaje-id') || '';
            const urlDestino = (
                this.dataset.urlEliminar
                || (viajeId ? `/eliminar-viaje/${viajeId}/` : '')
            );

            if (!urlDestino) {
                return;
            }

            if (window.Swal && typeof window.Swal.fire === 'function') {
                window.Swal.fire({
                    title: '¿Estás seguro?',
                    text: '¡No podrás revertir esto!',
                    icon: 'warning',
                    showCancelButton: true,
                    confirmButtonColor: '#3085d6',
                    cancelButtonColor: '#d33',
                    confirmButtonText: 'Sí, eliminarlo',
                    cancelButtonText: 'Cancelar'
                }).then((resultado) => {
                    if (resultado.isConfirmed) {
                        window.location.href = urlDestino;
                    }
                });
            } else if (window.confirm('¿Estás seguro de eliminar este viaje?')) {
                window.location.href = urlDestino;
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

