/**
 * Control unificado del menu lateral desplegable, eventos wheel, modales
 * y mesa de ayuda / buzon de soporte (soporte@inruta.me).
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
 * Cierra un modal de Bootstrap si esta abierto.
 * @param {string} idModal
 */
function cerrarModalBootstrap(idModal) {
    const elementoModal = document.getElementById(idModal);
    if (!elementoModal) {
        return;
    }
    if (window.bootstrap && window.bootstrap.Modal) {
        const instancia = window.bootstrap.Modal.getInstance(elementoModal);
        if (instancia) {
            instancia.hide();
        }
    } else if (window.$) {
        window.$(`#${idModal}`).modal('hide');
    }
}

/**
 * Inyecta el enlace en el menu lateral (si no existe) y el modal global
 * de Soporte y Buzon de Tickets (soporte@inruta.me).
 */
function configurarModalSoporteGlobal() {
    // 0. Asegurar boton "Cerrar sesion" en la barra superior junto a Perfil y Notificaciones
    if (!document.getElementById('btn-cerrar-sesion-header') && document.getElementById('modal-cerrar-sesion')) {
        const avatarHeader = document.getElementById('avatar-header-img');
        const linkPerfil = avatarHeader ? avatarHeader.closest('a') : null;
        const btnNotif = document.getElementById('notificaciones-btn');
        const contenedorNotif = btnNotif ? (btnNotif.closest('.position-relative') || btnNotif) : null;
        const ancla = linkPerfil || contenedorNotif;

        if (ancla && ancla.parentElement) {
            const btnSalirHeader = document.createElement('button');
            btnSalirHeader.type = 'button';
            btnSalirHeader.id = 'btn-cerrar-sesion-header';
            btnSalirHeader.className = (
                'btn btn-danger btn-sm ms-2 d-inline-flex align-items-center gap-1 fw-semibold'
            );
            btnSalirHeader.title = 'Cerrar sesión';
            btnSalirHeader.innerHTML = (
                "<i class='bx bx-log-out fs-6'></i>" +
                "<span class='d-none d-md-inline' title='Cerrar sesión'>Cerrar sesión</span>"
            );
            btnSalirHeader.addEventListener('click', (e) => {
                e.preventDefault();
                abrirModalBootstrap('modal-cerrar-sesion');
            });
            ancla.parentElement.appendChild(btnSalirHeader);
        }
    }
    // 1. Asegurar enlace en el menu lateral (#menuLateral) antes de Cerrar Sesion
    const listaMenu = document.querySelector('#menuLateral .list-group');
    if (listaMenu && !document.getElementById('Menu-soporte')) {
        const enlaceSoporte = document.createElement('a');
        enlaceSoporte.className = 'list-group-item list-group-item-action';
        enlaceSoporte.href = '#';
        enlaceSoporte.id = 'Menu-soporte';
        enlaceSoporte.innerHTML = (
            "<i class='bx bx-support me-2 text-danger'></i>Soporte y Ayuda"
        );
        const enlaceCerrar = document.getElementById('Cerrar-sesion');
        if (enlaceCerrar && enlaceCerrar.parentElement === listaMenu) {
            listaMenu.insertBefore(enlaceSoporte, enlaceCerrar);
        } else {
            listaMenu.appendChild(enlaceSoporte);
        }
    }

    // 2. Inyectar el modal #modal-soporte en el body si aun no existe
    if (!document.getElementById('modal-soporte')) {
        const contenedor = document.createElement('div');
        contenedor.innerHTML = `
        <div class="modal fade" id="modal-soporte" tabindex="-1" aria-labelledby="soporteModalLabel" aria-hidden="true">
            <div class="modal-dialog modal-dialog-centered">
                <div class="modal-content rounded-4 border-0 shadow">
                    <div class="modal-header bg-dark text-white rounded-top-4">
                        <h5 class="modal-title fw-bold" id="soporteModalLabel">
                            <i class='bx bx-support text-danger me-2'></i>Soporte y Buzón de Ayuda
                        </h5>
                        <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Cerrar"></button>
                    </div>
                    <div class="modal-body p-4 text-dark">
                        <div class="p-3 mb-3 bg-light rounded-3 border d-flex align-items-center justify-content-between flex-wrap gap-2">
                            <div>
                                <small class="text-secondary d-block fw-semibold">Canal oficial de contacto</small>
                                <a href="mailto:soporte@inruta.me" class="fw-bold text-danger text-decoration-none fs-6">
                                    <i class='bx bx-envelope me-1'></i>soporte@inruta.me
                                </a>
                            </div>
                            <a href="mailto:soporte@inruta.me" class="btn btn-sm btn-outline-dark">
                                <i class='bx bx-link-external me-1'></i>Enviar correo
                            </a>
                        </div>

                        <form id="form-ticket-soporte">
                            <div class="mb-3">
                                <label for="soporte-categoria" class="form-label fw-semibold small">Categoría de tu consulta</label>
                                <select id="soporte-categoria" class="form-select" required>
                                    <option value="" disabled selected>Selecciona un motivo...</option>
                                    <option value="Incidencia en un viaje o reserva">Incidencia en un viaje o reserva</option>
                                    <option value="Problema técnico o visual en la app">Problema técnico o visual en la app</option>
                                    <option value="Privacidad, cuenta o datos personales">Privacidad, cuenta o datos personales</option>
                                    <option value="Sugerencia o comentario en buzón">Sugerencia o comentario en buzón</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="soporte-asunto" class="form-label fw-semibold small">Asunto breve</label>
                                <input type="text" id="soporte-asunto" class="form-control" maxlength="100" placeholder="Ej: Duda con confirmación de cupo" required>
                            </div>
                            <div class="mb-3">
                                <label for="soporte-mensaje" class="form-label fw-semibold small">Cuéntanos qué ocurrió o cómo podemos ayudarte</label>
                                <textarea id="soporte-mensaje" class="form-control" rows="3" maxlength="600" placeholder="Escribe aquí los detalles de tu solicitud..." required></textarea>
                            </div>
                            <div class="alert alert-secondary py-2 px-3 small mb-3">
                                <i class='bx bx-info-circle me-1'></i>
                                Si se trata de una urgencia en ruta, utiliza el botón <strong>Llamar a Emergencias (133)</strong> en tu panel de viaje.
                            </div>
                            <div class="d-flex justify-content-end gap-2">
                                <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancelar</button>
                                <button type="submit" class="btn btn-danger fw-semibold px-4">
                                    <i class='bx bx-send me-1'></i>Enviar Ticket
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            </div>
        </div>`;
        if (contenedor.firstElementChild) {
            document.body.appendChild(contenedor.firstElementChild);
        }
    }

    // 3. Manejar el envio del ticket en modo prototipo (localStorage + SweetAlert2)
    const formTicket = /** @type {HTMLFormElement | null} */ (
        document.getElementById('form-ticket-soporte')
    );
    if (formTicket && !formTicket.dataset.inicializado) {
        formTicket.dataset.inicializado = 'true';
        formTicket.addEventListener('submit', (evento) => {
            evento.preventDefault();
            const selectCat = /** @type {HTMLSelectElement | null} */ (
                document.getElementById('soporte-categoria')
            );
            const inputAsunto = /** @type {HTMLInputElement | null} */ (
                document.getElementById('soporte-asunto')
            );
            const inputMensaje = /** @type {HTMLTextAreaElement | null} */ (
                document.getElementById('soporte-mensaje')
            );

            const categoria = (selectCat && selectCat.value) || 'General';
            const asunto = (inputAsunto && inputAsunto.value.trim()) || '';
            const mensaje = (inputMensaje && inputMensaje.value.trim()) || '';
            const folio = `TCK-INR-${Math.floor(10000 + Math.random() * 90000)}`;

            try {
                const previos = JSON.parse(
                    localStorage.getItem('ticketsSoporteInRuta') || '[]'
                );
                previos.unshift({
                    folio,
                    categoria,
                    asunto,
                    mensaje,
                    fecha: new Date().toISOString(),
                });
                localStorage.setItem(
                    'ticketsSoporteInRuta',
                    JSON.stringify(previos.slice(0, 20))
                );
            } catch {
                // Ignorar si localStorage esta restringido
            }

            formTicket.reset();
            cerrarModalBootstrap('modal-soporte');

            const textoConfirmacion = (
                `Tu solicitud (${categoria}) fue registrada con el folio #${folio}. ` +
                `Nuestro equipo te responderá a tu correo institucional desde soporte@inruta.me.`
            );

            if (window.Swal && typeof window.Swal.fire === 'function') {
                window.Swal.fire({
                    icon: 'success',
                    title: `¡Ticket #${folio} enviado!`,
                    text: textoConfirmacion,
                    confirmButtonText: 'Entendido',
                    confirmButtonColor: '#212529',
                });
            } else {
                window.alert(textoConfirmacion);
            }
        });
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

    configurarModalSoporteGlobal();

    const mapaBotonesModales = [
        { idBoton: 'Menu-acc', idModal: 'modal-acc' },
        { idBoton: 'Menu-configuracion', idModal: 'modal-configuracion' },
        { idBoton: 'Menu-soporte', idModal: 'modal-soporte' },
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