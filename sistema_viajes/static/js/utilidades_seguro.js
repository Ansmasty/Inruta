/**
 * Utilidades de seguridad para prevencion de XSS, manipulacion segura del DOM,
 * catalogo de coordenadas de las 19 comunas e iconos de mapas Leaflet.
 */

const COORDENADA_SALIDA_INACAP = [-36.7820, -73.0755];

/** @type {Record<string, [number, number]>} */
const CATALOGO_COORDENADAS_INRUTA = {
    'Estacionamiento Principal': [-36.7820, -73.0755],
    'Estacionamiento Torre A': [-36.7820, -73.0755],
    'Estacionamiento Torre B': [-36.7820, -73.0755],
    'Arauco': [-37.2464, -73.3175],
    'Cañete': [-37.8014, -73.3961],
    'Chiguayante': [-36.9157, -73.0239],
    'Concepción': [-36.8270, -73.0503],
    'Contulmo': [-38.0131, -73.2269],
    'Coronel': [-37.0305, -73.1408],
    'Curanilahue': [-37.4778, -73.3444],
    'Florida': [-36.8228, -72.6625],
    'Hualpén': [-36.7937, -73.0978],
    'Hualqui': [-36.9758, -72.9383],
    'Lebu': [-37.6083, -73.6536],
    'Los Álamos': [-37.6272, -73.4619],
    'Lota': [-37.0944, -73.1583],
    'Penco': [-36.7378, -72.9961],
    'San Pedro de la Paz': [-36.8407, -73.1042],
    'Santa Juana': [-37.1764, -72.9386],
    'Talcahuano': [-36.7249, -73.1168],
    'Tomé': [-36.6178, -72.9567],
    'Tirúa': [-38.3411, -73.4908],
};

/**
 * Resuelve las coordenadas [lat, lng] de una comuna o estacionamiento de sede.
 * @param {string} nombre
 * @param {boolean} [esOrigen=false]
 * @returns {[number, number]}
 */
function obtenerCoordenadaMapaInRuta(nombre, esOrigen = false) {
    const limpio = (nombre || '').trim();
    if (limpio && CATALOGO_COORDENADAS_INRUTA[limpio]) {
        return CATALOGO_COORDENADAS_INRUTA[limpio];
    }
    return esOrigen ? COORDENADA_SALIDA_INACAP : [-36.8270, -73.0503];
}

/**
 * Genera un nodo DOM seguro para contenido de popups en mapas Leaflet.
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

/**
 * Crea un pin personalizado de Leaflet con icono de auto para el Origen (salida)
 * o bandera para el Destino.
 *
 * @param {'origen'|'destino'} tipo
 * @returns {any} Instancia L.divIcon o undefined si Leaflet no esta cargado.
 */
function crearIconoMapaInRuta(tipo) {
    if (typeof window.L === 'undefined' || typeof window.L.divIcon !== 'function') {
        return undefined;
    }
    const esOrigen = tipo === 'origen';
    const colorFondo = esOrigen ? '#dc3545' : '#212529';
    const claseIcono = esOrigen ? 'bx bxs-car' : 'bx bxs-flag-checkered';
    const htmlPin = (
        `<div style="width:38px;height:38px;border-radius:50%;background:${colorFondo};` +
        `border:3px solid #ffffff;box-shadow:0 4px 10px rgba(0,0,0,0.32);` +
        `display:flex;align-items:center;justify-content:center;color:#ffffff;">` +
        `<i class="${claseIcono}" style="font-size:20px;line-height:1;"></i>` +
        `</div>`
    );
    return window.L.divIcon({
        className: 'inruta-map-pin-custom',
        html: htmlPin,
        iconSize: [38, 38],
        iconAnchor: [19, 19],
        popupAnchor: [0, -18],
    });
}