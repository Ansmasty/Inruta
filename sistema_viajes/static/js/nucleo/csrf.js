/**
 * Utilidades para la obtencion segura del token CSRF en InRuta.
 */

/**
 * Obtiene el valor de una cookie por su nombre.
 * @param {string} nombre
 * @returns {string}
 */
function obtenerCookie(nombre) {
    let valorCookie = '';
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i += 1) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, nombre.length + 1) === (`${nombre}=`)) {
                valorCookie = decodeURIComponent(
                    cookie.substring(nombre.length + 1)
                );
                break;
            }
        }
    }
    return valorCookie;
}

/**
 * Resuelve el token CSRF consultando meta tags, inputs ocultos y cookies.
 * @returns {string}
 */
export function obtenerTokenCsrf() {
    const metaTag = document.querySelector('meta[name="csrf-token"]');
    if (metaTag && metaTag.getAttribute('content')) {
        return metaTag.getAttribute('content');
    }

    const inputCsrf = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );
    if (inputCsrf && inputCsrf.value) {
        return inputCsrf.value;
    }

    return obtenerCookie('csrftoken') || '';
}

