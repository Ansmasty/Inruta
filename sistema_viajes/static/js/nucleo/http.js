// @ts-check
/**
 * Cliente HTTP unificado con soporte automatico para CSRF y AJAX.
 *
 * @typedef {object} RespuestaJsonEstandar
 * @property {boolean} success - Indica si la operacion concluyo con exito.
 * @property {string} message - Mensaje explicativo o de error.
 * @property {string} [tipo_usuario] - Tipo de rol asignado si aplica.
 * @property {string} [estado] - Estado asignado a la entidad tras la accion.
 */
import { obtenerTokenCsrf } from './csrf.js';

/**
 * Ejecuta una peticion HTTP agregando encabezados de seguridad y AJAX.
 * @param {string} url - Ruta relativa o absoluta del endpoint de destino.
 * @param {RequestInit} [opciones={}] - Opciones nativas de configuracion fetch.
 * @returns {Promise<Response>} Promesa con la respuesta HTTP obtenida.
 */
export async function peticionHttp(url, opciones = {}) {
    const cabeceras = new Headers(opciones.headers || {});

    const tokenCsrf = obtenerTokenCsrf();
    if (tokenCsrf && !cabeceras.has('X-CSRFToken')) {
        cabeceras.set('X-CSRFToken', tokenCsrf);
    }
    if (!cabeceras.has('X-Requested-With')) {
        cabeceras.set('X-Requested-With', 'XMLHttpRequest');
    }

    const configuracion = {
        ...opciones,
        headers: cabeceras,
        credentials: opciones.credentials || 'same-origin'
    };

    return fetch(url, configuracion);
}

/**
 * Envia una solicitud POST procesando FormData u objetos serializables.
 * @param {string} url - Ruta de destino de la peticion POST.
 * @param {FormData|object|string|null} cuerpo - Datos enviados en el cuerpo.
 * @param {RequestInit} [opcionesAdicionales={}] - Configuraciones adicionales.
 * @returns {Promise<Response>} Promesa con la respuesta del servidor.
 */
export async function peticionPost(url, cuerpo, opcionesAdicionales = {}) {
    /** @type {RequestInit} */
    const opciones = {
        method: 'POST',
        ...opcionesAdicionales
    };

    if (cuerpo instanceof FormData || typeof cuerpo === 'string') {
        opciones.body = cuerpo;
    } else if (cuerpo !== null && typeof cuerpo === 'object') {
        const cabeceras = new Headers(opciones.headers || {});
        if (!cabeceras.has('Content-Type')) {
            cabeceras.set('Content-Type', 'application/json');
        }
        opciones.headers = cabeceras;
        opciones.body = JSON.stringify(cuerpo);
    }

    return peticionHttp(url, opciones);
}

/**
 * Envia una solicitud GET con encabezados AJAX preconfigurados.
 * @param {string} url - Endpoint GET que se consultara.
 * @param {RequestInit} [opcionesAdicionales={}] - Opciones fetch adicionales.
 * @returns {Promise<Response>} Promesa con la respuesta del servidor.
 */
export async function peticionGet(url, opcionesAdicionales = {}) {
    return peticionHttp(url, {
        method: 'GET',
        ...opcionesAdicionales
    });
}
