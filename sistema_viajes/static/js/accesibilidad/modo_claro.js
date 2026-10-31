/**
 * Gestion de preferencia y alternancia de Modo Claro con persistencia local.
 */
const CLAVE_ALMACENAMIENTO = 'inruta_modo_claro';
const CLASE_MODO_CLARO = 'modo-claro';

/**
 * Aplica el estado de modo claro en el elemento body.
 * @param {boolean} activo
 */
function aplicarModoClaro(activo) {
    if (activo) {
        document.body.classList.add(CLASE_MODO_CLARO);
    } else {
        document.body.classList.remove(CLASE_MODO_CLARO);
    }
}

/**
 * Inicializa el listener del checkbox de modo claro y restaura la preferencia.
 */
export function inicializarModoClaro() {
    const preferenciaGuardada = localStorage.getItem(CLAVE_ALMACENAMIENTO);
    const estadoActivo = preferenciaGuardada === 'true';

    aplicarModoClaro(estadoActivo);

    const checkbox = document.getElementById('modo-claro');
    if (checkbox) {
        checkbox.checked = estadoActivo;
        checkbox.addEventListener('change', function() {
            const activo = this.checked;
            aplicarModoClaro(activo);
            localStorage.setItem(CLAVE_ALMACENAMIENTO, String(activo));
        });
    }

    const btnGuardarAcc = document.getElementById('guardar-accesibilidad');
    if (btnGuardarAcc) {
        btnGuardarAcc.addEventListener('click', function() {
            const modalAcc = document.getElementById('modal-acc');
            if (modalAcc && window.bootstrap && window.bootstrap.Modal) {
                const instancia = window.bootstrap.Modal.getInstance(modalAcc);
                if (instancia) {
                    instancia.hide();
                }
            } else if (window.$) {
                window.$('#modal-acc').modal('hide');
            }
        });
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarModoClaro);
} else {
    inicializarModoClaro();
}

