/**
 * Asistente de voz accesible utilizando Web Speech API.
 */
const CLAVE_ALMACENAMIENTO_VOZ = 'inruta_asistente_voz';

/**
 * Sintetiza y verbaliza el texto provisto mediante SpeechSynthesis.
 * @param {string} texto
 */
export function verbalizarTexto(texto) {
    if (!window.speechSynthesis) {
        return;
    }

    const locucion = new SpeechSynthesisUtterance(texto);
    locucion.lang = 'es-ES';
    locucion.pitch = 1;
    locucion.rate = 1;

    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(locucion);
}

/**
 * Inicializa el asistente de voz y los eventos de lectura para botones.
 */
export function inicializarAsistenteVoz() {
    const speakCheckbox = document.querySelector('#asistente-voz');
    const speakButtons = document.querySelectorAll('.speak-btn');

    if (speakCheckbox) {
        const guardado = localStorage.getItem(CLAVE_ALMACENAMIENTO_VOZ);
        if (guardado !== null) {
            speakCheckbox.checked = guardado === 'true';
        }

        speakCheckbox.addEventListener('change', function() {
            localStorage.setItem(
                CLAVE_ALMACENAMIENTO_VOZ,
                String(this.checked)
            );
        });
    }

    speakButtons.forEach((boton) => {
        boton.addEventListener('click', () => {
            if (speakCheckbox && speakCheckbox.checked) {
                const texto = boton.innerText || boton.textContent || '';
                if (texto.trim()) {
                    verbalizarTexto(texto.trim());
                }
            }
        });
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarAsistenteVoz);
} else {
    inicializarAsistenteVoz();
}

