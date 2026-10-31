/**
 * Visualizacion geografica en Leaflet para pasajeros con coordenadas dinamicas.
 */

/**
 * Obtiene el catalogo de coordenadas inyectado desde el backend con json_script.
 * @returns {Record<string, [number, number]>}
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
 * @param {string} etiqueta
 * @param {string} valor
 * @returns {HTMLElement}
 */
function crearPopupSeguro(etiqueta, valor) {
    if (typeof window.crearContenidoPopup === 'function') {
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
    if (typeof window.L === 'undefined') {
        return;
    }

    const modalElement = document.getElementById('modalMapaRuta');
    if (!modalElement) {
        return;
    }

    const catalogoCoordenadas = obtenerCoordenadasComunas();
    let mapaModal = null;
    let grupoMarcadores = null;

    let instanciaModal = null;
    if (window.bootstrap && window.bootstrap.Modal) {
        instanciaModal = window.bootstrap.Modal.getOrCreateInstance(modalElement);
    }

    document.querySelectorAll('.btn-ver-mapa').forEach((boton) => {
        boton.addEventListener('click', () => {
            const origen = boton.dataset.origen || '';
            const destino = boton.dataset.destino || '';

            const infoModal = document.getElementById('mapa-modal-info');
            if (infoModal) {
                infoModal.textContent = `${origen} ➔ ${destino}`;
            }

            if (instanciaModal) {
                instanciaModal.show();
            } else if (window.$) {
                window.$(modalElement).modal('show');
            }

            const alMostrarModal = () => {
                if (!mapaModal) {
                    mapaModal = window.L.map('mapa-modal-container').setView(
                        [-36.82, -73.05],
                        11
                    );
                    window.L.tileLayer(
                        'https://tile.openstreetmap.de/{z}/{x}/{y}.png',
                        {
                            attribution: '&copy; OpenStreetMap contributors',
                            maxZoom: 18,
                            referrerPolicy: 'no-referrer-when-downgrade'
                        }
                    ).addTo(mapaModal);
                    grupoMarcadores = window.L.featureGroup().addTo(mapaModal);
                }

                mapaModal.invalidateSize();
                grupoMarcadores.clearLayers();

                const coordsOrigen = (
                    catalogoCoordenadas[origen]
                    || [-36.7942, -73.0645]
                );
                const coordsDestino = (
                    catalogoCoordenadas[destino]
                    || [-36.8270, -73.0503]
                );

                const mOrigen = window.L.marker(coordsOrigen)
                    .bindPopup(crearPopupSeguro('Origen:', origen))
                    .addTo(grupoMarcadores);

                const mDestino = window.L.marker(coordsDestino)
                    .bindPopup(crearPopupSeguro('Destino:', destino))
                    .addTo(grupoMarcadores);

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

