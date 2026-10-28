/**
 * Utilidades de seguridad para prevencion de XSS y manipulacion segura del DOM.
 */

/**
 * Genera un nodo DOM seguro para contenido de popups en mapas Leaflet u otros
 * contenedores, asegurando que los valores de entrada de usuario se inserten
 * como texto plano sin interpretacion HTML.
 *
 * @param {string} etiqueta - Texto del rotulo en negrita (ej: 'Origen:', 'Destino:').
 * @param {string} valor - Texto del valor ingresado por el usuario.
 * @returns {HTMLSpanElement} Elemento contenedor seguro para pasar a bindPopup.
 */
function crearContenidoPopup(etiqueta, valor) {
    const contenedor = document.createElement('span');
    const negrita = document.createElement('b');
    negrita.textContent = etiqueta;
    contenedor.appendChild(negrita);
    contenedor.appendChild(document.createTextNode(' ' + (valor != null ? valor : '')));
    return contenedor;
}

