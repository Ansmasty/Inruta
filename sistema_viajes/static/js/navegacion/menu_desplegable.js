/**
 * Control unificado del menu lateral desplegable, eventos wheel y modales.
 */

/**
 * Muestra un modal de Bootstrap compatible con Bootstrap 5 o jQuery.
 * @param {string} idModal
 */
export function abrirModalBootstrap(idModal) {
    const elementoModal = document.getElementById(idModal);
    if (!elementoModal) {
        return;
    }

    if (window.bootstrap && window.bootstrap.Modal) {
        const instancia = window.bootstrap.Modal.getOrCreateInstance(
            elementoModal
        );
        instancia.show();
    } else if (window.$) {
        window.$(`#${idModal}`).modal('show');
    }
}

/**
 * Configura los eventos del menu desplegable, navegacion y desplazamiento.
 */
export function inicializarMenuDesplegable() {
    const botonMenu = document.querySelector('.boton-menu-desplegable');
    const menuDesplegable = document.querySelector('.menu-desplegable');
    const wrapper = document.querySelector('.wrapper');

    if (wrapper) {
        wrapper.addEventListener('wheel', function(e) {
            const delta = e.deltaY;
            const alTope = wrapper.scrollTop === 0 && delta < 0;
            const alFondo = (
                wrapper.scrollHeight - wrapper.scrollTop === wrapper.clientHeight
                && delta > 0
            );

            if (alTope) {
                e.preventDefault();
                window.scrollBy(0, -1000);
            } else if (alFondo) {
                e.preventDefault();
                window.scrollBy(0, 1000);
            }
        });
    }

    if (botonMenu && menuDesplegable) {
        botonMenu.addEventListener('click', () => {
            menuDesplegable.classList.toggle('show');
            if (wrapper) {
                if (menuDesplegable.classList.contains('show')) {
                    wrapper.style.display = 'none';
                } else {
                    wrapper.style.display = 'block';
                }
            }
        });
    }

    const mapaBotonesModales = [
        { idBoton: 'Menu-acc', idModal: 'modal-acc' },
        { idBoton: 'Menu-configuracion', idModal: 'modal-configuracion' },
        { idBoton: 'Cerrar-sesion', idModal: 'modal-cerrar-sesion' },
        { idBoton: 'eliminar-cuenta', idModal: 'modal-eliminar-cuenta' }
    ];

    mapaBotonesModales.forEach(({ idBoton, idModal }) => {
        const boton = document.getElementById(idBoton);
        if (boton) {
            boton.addEventListener('click', (evento) => {
                evento.preventDefault();
                abrirModalBootstrap(idModal);
            });
        }
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarMenuDesplegable);
} else {
    inicializarMenuDesplegable();
}

