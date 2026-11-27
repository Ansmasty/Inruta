// @ts-check
/**
 * Control del modal de asignacion de recompensas en el ranking de colaboradores
 * con captura directa de token y retroalimentacion mediante SweetAlert2.
 */

/**
 * Muestra una alerta con SweetAlert2 o alert nativo de respaldo.
 * @param {string} titulo
 * @param {string} texto
 * @param {'success'|'error'|'warning'|'info'} [icono='warning']
 */
function mostrarAlertaRanking(titulo, texto, icono = 'warning') {
    // @ts-ignore
    if (window.Swal && typeof window.Swal.fire === 'function') {
        // @ts-ignore
        return window.Swal.fire({
            title: titulo,
            text: texto,
            icon: icono,
            confirmButtonColor: icono === 'success' ? '#198754' : '#dc3545',
            confirmButtonText: 'Entendido',
        });
    }
    window.alert(`${titulo}: ${texto}`);
    return Promise.resolve();
}

/**
 * Cierra el modal de recompensas (#rewardModal).
 * @param {HTMLElement} modalRecompensa
 */
function cerrarModalRecompensa(modalRecompensa) {
    modalRecompensa.classList.remove('show');
    modalRecompensa.style.display = 'none';
    modalRecompensa.setAttribute('aria-hidden', 'true');
    // @ts-ignore
    if (window.bootstrap && window.bootstrap.Modal) {
        // @ts-ignore
        const instancia = window.bootstrap.Modal.getInstance(modalRecompensa);
        if (instancia) {
            instancia.hide();
        }
    }
}

/**
 * Configura los eventos del modal de asignacion de beneficios y envio AJAX.
 */
export function inicializarRanking() {
    const modalRecompensa = document.getElementById('rewardModal');
    if (!modalRecompensa) {
        return;
    }

    const spanRef = document.getElementById('selectedUserRef');
    const inputToken = /** @type {HTMLInputElement | null} */ (
        document.getElementById('usuarioToken')
    );
    const selectRecompensa = /** @type {HTMLSelectElement | null} */ (
        document.getElementById('recompensa')
    );
    const formRecompensa = /** @type {HTMLFormElement | null} */ (
        modalRecompensa.querySelector('form')
    );

    /**
     * Carga los datos del colaborador seleccionado en el modal.
     * @param {HTMLElement | null} boton
     */
    const cargarColaboradorEnModal = (boton) => {
        if (!boton) {
            return;
        }
        const referenciaUsuario = boton.dataset.userRef || '';
        const tokenUsuario = boton.dataset.userToken || '';
        if (spanRef) {
            spanRef.textContent = referenciaUsuario;
        }
        if (inputToken) {
            inputToken.value = tokenUsuario;
        }
    };

    // 1. Capturar clic directo en los botones "Beneficio" (compatible con admin.js)
    document.querySelectorAll('[data-bs-target="#rewardModal"]').forEach((btn) => {
        btn.addEventListener('click', () => {
            if (btn instanceof HTMLElement) {
                cargarColaboradorEnModal(btn);
            }
        });
    });

    // 2. Respaldo si se dispara evento nativo Bootstrap show.bs.modal
    modalRecompensa.addEventListener('show.bs.modal', (evento) => {
        // @ts-ignore
        const activador = /** @type {HTMLElement | null} */ (evento.relatedTarget);
        cargarColaboradorEnModal(activador);
    });

    // 3. Interceptar submit del formulario para responder con SweetAlert2
    if (formRecompensa) {
        formRecompensa.addEventListener('submit', async (evento) => {
            evento.preventDefault();

            const refActual = (spanRef && spanRef.textContent) || 'el colaborador';
            const tokenActual = (inputToken && inputToken.value.trim()) || '';
            const recompensaId = (selectRecompensa && selectRecompensa.value) || '';

            if (!tokenActual) {
                cerrarModalRecompensa(modalRecompensa);
                await mostrarAlertaRanking(
                    'Colaborador no identificado',
                    'No se pudo obtener la referencia del beneficiario. Intenta seleccionarlo nuevamente.',
                    'error'
                );
                return;
            }

            if (!recompensaId) {
                cerrarModalRecompensa(modalRecompensa);
                await mostrarAlertaRanking(
                    'Sin beneficios disponibles',
                    'Actualmente no hay recompensas o partnerships activos seleccionados para otorgar.',
                    'warning'
                );
                return;
            }

            const btnSubmit = /** @type {HTMLButtonElement | null} */ (
                formRecompensa.querySelector('button[type="submit"]')
            );
            const textoOriginal = btnSubmit ? btnSubmit.textContent : 'Asignar beneficio';
            if (btnSubmit) {
                btnSubmit.disabled = true;
                btnSubmit.textContent = 'Procesando...';
            }

            try {
                const urlDestino = (
                    formRecompensa.getAttribute('action')
                    || window.location.pathname
                );
                const respuesta = await fetch(urlDestino, {
                    method: 'POST',
                    body: new FormData(formRecompensa),
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                });

                cerrarModalRecompensa(modalRecompensa);

                if (respuesta.ok) {
                    await mostrarAlertaRanking(
                        '¡Beneficio asignado!',
                        `Se ha otorgado el beneficio institucional correctamente a la referencia ${refActual}.`,
                        'success'
                    );
                } else {
                    const mensajeServidor = (await respuesta.text()).trim();
                    await mostrarAlertaRanking(
                        'No fue posible asignar el beneficio',
                        mensajeServidor || 'El beneficiario o la recompensa no cumplen los criterios requeridos.',
                        respuesta.status === 403 ? 'warning' : 'error'
                    );
                }
            } catch {
                cerrarModalRecompensa(modalRecompensa);
                await mostrarAlertaRanking(
                    'Error de conexión',
                    'No fue posible comunicarse con el servidor para registrar el beneficio.',
                    'error'
                );
            } finally {
                if (btnSubmit) {
                    btnSubmit.disabled = false;
                    btnSubmit.textContent = textoOriginal;
                }
            }
        });
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarRanking);
} else {
    inicializarRanking();
}