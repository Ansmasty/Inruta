// @ts-check
/**
 * Visualizacion geografica en Leaflet para pasajeros con coordenadas dinamicas.
 *
 * @typedef {Record<string, [number, number]>} CatalogoCoordenadas
 * @typedef {[number, number]} ParCoordenadas
 */

/**
 * Obtiene el catalogo de coordenadas inyectado desde el backend con json_script.
 * @returns {CatalogoCoordenadas} Diccionario de comunas y coordenadas [lat, lng].
 */
function obtenerCoordenadasComunas() {
    const scriptElement = document.getElementById('coordenadas-comunas-data');
    if (!scriptElement || !scriptElement.textContent) {
        return {};
    }
    try {
        return JSON.parse(scriptElement.textContent);
    } catch {
        return {};
    }
}

/**
 * Genera el contenedor seguro para el popup del marcador sin innerHTML inseguro.
 * @param {string} etiqueta - Etiqueta descriptiva (ej. "Origen:", "Destino:").
 * @param {string} valor - Valor textual del punto geografico.
 * @returns {HTMLElement} Elemento DOM seguro para bindPopup de Leaflet.
 */
function crearPopupSeguro(etiqueta, valor) {
    // @ts-ignore
    if (typeof window.crearContenidoPopup === 'function') {
        // @ts-ignore
        return window.crearContenidoPopup(etiqueta, valor);
    }
    const contenedor = document.createElement('div');
    const strong = document.createElement('strong');
    strong.textContent = `${etiqueta} `;
    contenedor.appendChild(strong);
    contenedor.appendChild(document.createTextNode(valor || ''));
    return contenedor;
}

/**
 * Inicializa la interaccion del modal y renderizado de ruta en Leaflet.
 */
export function inicializarMapaPasajero() {
    // @ts-ignore
    if (typeof window.L === 'undefined') {
        return;
    }

    const modalElement = document.getElementById('modalMapaRuta');
    if (!modalElement) {
        return;
    }

    const catalogoCoordenadas = obtenerCoordenadasComunas();
    /** @type {any} */
    let mapaModal = null;
    /** @type {any} */
    let grupoMarcadores = null;

    let instanciaModal = null;
    // @ts-ignore
    if (window.bootstrap && window.bootstrap.Modal) {
        // @ts-ignore
        instanciaModal = window.bootstrap.Modal.getOrCreateInstance(modalElement);
    }

    /** @type {NodeListOf<HTMLElement>} */
    const botones = document.querySelectorAll('.btn-ver-mapa');
    botones.forEach((boton) => {
        boton.addEventListener('click', () => {
            const origen = boton.dataset.origen || '';
            const destino = boton.dataset.destino || '';

            const infoModal = document.getElementById('mapa-modal-info');
            if (infoModal) {
                infoModal.textContent = `${origen} ➔ ${destino}`;
            }

            if (instanciaModal) {
                instanciaModal.show();
            // @ts-ignore
            } else if (window.$) {
                // @ts-ignore
                window.$(modalElement).modal('show');
            }

            const alMostrarModal = () => {
                if (!mapaModal) {
                    // @ts-ignore
                    mapaModal = window.L.map('mapa-modal-container').setView(
                        [-36.82, -73.05],
                        11
                    );
                    // @ts-ignore
                    window.L.tileLayer(
                        'https://tile.openstreetmap.de/{z}/{x}/{y}.png',
                        {
                            attribution: '&copy; OpenStreetMap contributors',
                            maxZoom: 18,
                            referrerPolicy: 'no-referrer-when-downgrade'
                        }
                    ).addTo(mapaModal);
                    // @ts-ignore
                    grupoMarcadores = window.L.featureGroup().addTo(mapaModal);
                }

                mapaModal.invalidateSize();
                grupoMarcadores.clearLayers();

                /** @type {ParCoordenadas} */
                const coordsOrigen = (
                    catalogoCoordenadas[origen]
                    // @ts-ignore
                    || (typeof window.obtenerCoordenadaMapaInRuta === 'function'
                        // @ts-ignore
                        ? window.obtenerCoordenadaMapaInRuta(origen, true)
                        : [-36.7820, -73.0755])
                );
                /** @type {ParCoordenadas} */
                const coordsDestino = (
                    catalogoCoordenadas[destino]
                    // @ts-ignore
                    || (typeof window.obtenerCoordenadaMapaInRuta === 'function'
                        // @ts-ignore
                        ? window.obtenerCoordenadaMapaInRuta(destino, false)
                        : [-36.8270, -73.0503])
                );

                // @ts-ignore
                const iconoAuto = typeof window.crearIconoMapaInRuta === 'function'
                    // @ts-ignore
                    ? window.crearIconoMapaInRuta('origen')
                    : undefined;
                // @ts-ignore
                const iconoDestino = typeof window.crearIconoMapaInRuta === 'function'
                    // @ts-ignore
                    ? window.crearIconoMapaInRuta('destino')
                    : undefined;

                // @ts-ignore
                window.L.marker(
                    coordsOrigen,
                    iconoAuto ? { icon: iconoAuto } : undefined
                )
                    .bindPopup(crearPopupSeguro('Salida (Vehículo):', origen))
                    .addTo(grupoMarcadores)
                    .openPopup();

                // @ts-ignore
                window.L.marker(
                    coordsDestino,
                    iconoDestino ? { icon: iconoDestino } : undefined
                )
                    .bindPopup(crearPopupSeguro('Destino:', destino))
                    .addTo(grupoMarcadores);

                // @ts-ignore
                window.L.polyline([coordsOrigen, coordsDestino], {
                    color: '#0d6efd',
                    weight: 4,
                    dashArray: '8, 8'
                }).addTo(grupoMarcadores);

                mapaModal.fitBounds(grupoMarcadores.getBounds(), {
                    padding: [40, 40]
                });
            };

            modalElement.addEventListener('shown.bs.modal', alMostrarModal, {
                once: true
            });
        });
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarMapaPasajero);
} else {
    inicializarMapaPasajero();
}
