/**
 * Control del modal de asignacion de recompensas en el ranking de colaboradores.
 */

/**
 * Configura los eventos del modal de asignacion de beneficios.
 */
export function inicializarRanking() {
    const modalRecompensa = document.getElementById('rewardModal');
    if (!modalRecompensa) {
        return;
    }

    modalRecompensa.addEventListener('show.bs.modal', (evento) => {
        const elementoActivador = evento.relatedTarget;
        const referenciaUsuario = elementoActivador?.dataset.userRef || '';
        const tokenUsuario = elementoActivador?.dataset.userToken || '';

        const spanRef = document.getElementById('selectedUserRef');
        if (spanRef) {
            spanRef.textContent = referenciaUsuario;
        }

        const inputToken = document.getElementById('usuarioToken');
        if (inputToken) {
            inputToken.value = tokenUsuario;
        }
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarRanking);
} else {
    inicializarRanking();
}

