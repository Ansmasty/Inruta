/**
 * Cliente HTTP unificado con soporte automatico para CSRF y AJAX.
 */
import { obtenerTokenCsrf } from './csrf.js';

/**
 * Ejecuta una peticion HTTP agregando encabezados de seguridad y AJAX.
 * @param {string} url
 * @param {RequestInit} [opciones={}]
 * @returns {Promise<Response>}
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
 * @param {string} url
 * @param {FormData|object|string|null} cuerpo
 * @param {RequestInit} [opcionesAdicionales={}]
 * @returns {Promise<Response>}
 */
export async function peticionPost(url, cuerpo, opcionesAdicionales = {}) {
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
 * Envia una solicitud GET con encabezados AJAX.
 * @param {string} url
 * @param {RequestInit} [opcionesAdicionales={}]
 * @returns {Promise<Response>}
 */
export async function peticionGet(url, opcionesAdicionales = {}) {
    return peticionHttp(url, {
        method: 'GET',
        ...opcionesAdicionales
    });
}

