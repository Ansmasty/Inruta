// @ts-check
/**
 * Modulo para desplegar errores de validacion del servidor provistos en atributos data-error.
 */

/**
 * Detecta y despliega alertas de validacion del servidor pasadas mediante data-error.
 * @returns {void}
 */
export function inicializarAlertasServidor() {
    const elementoConError = (
        (document.body && document.body.dataset && document.body.dataset.error)
            ? document.body
            : document.querySelector('[data-error]')
    );
    if (!elementoConError) {
        return;
    }

    const errorMensaje = (
        elementoConError.getAttribute('data-error')
        || (elementoConError instanceof HTMLElement ? elementoConError.dataset.error : '')
    );
    if (!errorMensaje) {
        return;
    }

    const swalGlobal = window['Swal'];
    if (swalGlobal && typeof swalGlobal.fire === 'function') {
        swalGlobal.fire({
            icon: 'error',
            title: 'Error de validación',
            text: errorMensaje,
            confirmButtonColor: '#d33',
        });
    } else if (typeof window['mostrarAlerta'] === 'function') {
        window['mostrarAlerta']('error', 'Error de validación', errorMensaje);
    } else {
        window.alert(errorMensaje);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarAlertasServidor);
} else {
    inicializarAlertasServidor();
}

