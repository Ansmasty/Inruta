// @ts-check
/**
 * Controlador de la vista de inicio de sesion, alternancia de paneles,
 * modales legales y recuperacion de contrasena.
 *
 * @typedef {object} OpcionesAlerta
 * @property {string} [title] - Titulo de la alerta modal.
 * @property {string} [text] - Cuerpo textual descriptivo del mensaje.
 * @property {'success'|'error'|'warning'|'info'|'question'} [icon] - Icono visual.
 * @property {string} [confirmButtonText] - Texto del boton de confirmacion.
 */
import { peticionPost } from '../nucleo/http.js';
import { abrirModalBootstrap } from '../navegacion/menu_desplegable.js';

/**
 * Muestra alertas con SweetAlert2 si esta disponible o alert de respaldo.
 * @param {OpcionesAlerta} opciones - Parametros de visualizacion de alerta.
 * @returns {Promise<any>}
 */
function mostrarAlerta(opciones) {
    // @ts-ignore
    if (window.Swal && typeof window.Swal.fire === 'function') {
        // @ts-ignore
        return window.Swal.fire(opciones);
    }
    window.alert(opciones.text || opciones.title || '');
    return Promise.resolve();
}

/**
 * Configura la alternancia visual entre el formulario de login y registro.
 */
function configurarOverlay() {
    const overlay = document.getElementById('registro-overlay');
    const btnMostrarRegistro = document.getElementById('mostrar-registro');
    const btnMostrarRegistroOverlay = document.getElementById(
        'mostrar-registro-overlay'
    );
    const btnMostrarLoginOverlay = document.getElementById(
        'mostrar-login-overlay'
    );
    const btnVolver = document.getElementById('volver-login');
    const overlayContentRegistro = document.getElementById(
        'overlay-content-registro'
    );
    const overlayContentLogin = document.getElementById(
        'overlay-content-login'
    );

    if (!overlay) {
        return;
    }

    function mostrarOverlayIzquierda() {
        overlay?.classList.add('left');
        if (overlayContentRegistro) overlayContentRegistro.style.display = 'none';
        if (overlayContentLogin) overlayContentLogin.style.display = 'flex';
    }

    function mostrarOverlayDerecha() {
        overlay?.classList.remove('left');
        if (overlayContentRegistro) overlayContentRegistro.style.display = 'flex';
        if (overlayContentLogin) overlayContentLogin.style.display = 'none';
    }

    mostrarOverlayDerecha();

    if (btnMostrarRegistro) {
        btnMostrarRegistro.addEventListener('click', mostrarOverlayIzquierda);
    }
    if (btnMostrarRegistroOverlay) {
        btnMostrarRegistroOverlay.addEventListener(
            'click',
            mostrarOverlayIzquierda
        );
    }
    if (btnMostrarLoginOverlay) {
        btnMostrarLoginOverlay.addEventListener('click', mostrarOverlayDerecha);
    }
    if (btnVolver) {
        btnVolver.addEventListener('click', function(e) {
            e.preventDefault();
            mostrarOverlayDerecha();
        });
    }
}

/**
 * Configura el envio AJAX del formulario de inicio de sesion.
 */
function configurarFormularioLogin() {
    /** @type {HTMLFormElement|null} */
    const formLogin = /** @type {HTMLFormElement|null} */ (
        document.getElementById('form-login')
    );
    if (!formLogin) {
        return;
    }

    const urlLogin = (
        document.body.dataset.urlLogin
        || formLogin.action
        || '/iniciar-sesion/'
    );
    const urlConductor = (
        document.body.dataset.urlInicioConductor
        || '/inicio-conductor/'
    );
    const urlPasajero = (
        document.body.dataset.urlInicioPasajero
        || '/inicio-pasajero/'
    );

    formLogin.addEventListener('submit', async function(evento) {
        evento.preventDefault();
        const formData = new FormData(formLogin);

        try {
            const respuesta = await peticionPost(urlLogin, formData);
            if (!respuesta.ok) {
                throw new Error('Error de red en inicio de sesión');
            }
            const datos = await respuesta.json();

            if (datos.success) {
                await mostrarAlerta({
                    title: 'Éxito',
                    text: 'Inicio de sesión exitoso, ahora serás redirigido a la pagina principal',
                    icon: 'success',
                    confirmButtonText: 'OK'
                });

                if (datos.tipo_usuario === 'Conductor') {
                    window.location.href = urlConductor;
                } else if (datos.tipo_usuario === 'Pasajero') {
                    window.location.href = urlPasajero;
                }
            } else {
                await mostrarAlerta({
                    title: 'Ocurrio un Error',
                    text: `${datos.message}, intentalo nuevamente.`,
                    icon: 'error',
                    confirmButtonText: 'OK'
                });
            }
        } catch {
            await mostrarAlerta({
                title: 'Error',
                text: 'Ups! ocurrió un error, intentalo nuevamente.',
                icon: 'error',
                confirmButtonText: 'OK'
            });
        }
    });
}

/**
 * Configura la solicitud de recuperacion de contrasena institucional.
 */
function configurarRecuperacionContrasena() {
    /** @type {HTMLFormElement|null} */
    const formRecuperar = /** @type {HTMLFormElement|null} */ (
        document.getElementById('form-recuperar-contrasena')
    );
    const enlaceOlvido = document.getElementById('form-olv-link');

    if (enlaceOlvido) {
        enlaceOlvido.addEventListener('click', function(evento) {
            evento.preventDefault();
            abrirModalBootstrap('recuperarContrasenaModal');
        });
    }

    if (!formRecuperar) {
        return;
    }

    const urlRecuperacion = (
        document.body.dataset.urlRecuperacion
        || formRecuperar.action
        || '/solicitar-recuperacion/'
    );

    formRecuperar.addEventListener('submit', async function(evento) {
        evento.preventDefault();
        const formData = new FormData(formRecuperar);

        try {
            const respuesta = await peticionPost(urlRecuperacion, formData);
            const datos = await respuesta.json();

            await mostrarAlerta({
                title: datos.success ? 'Solicitud enviada' : 'No fue posible continuar',
                text: datos.message,
                icon: datos.success ? 'success' : 'error',
                confirmButtonText: 'OK'
            });
        } catch {
            await mostrarAlerta({
                title: 'Error',
                text: 'No se pudo procesar la solicitud.',
                icon: 'error',
                confirmButtonText: 'OK'
            });
        }
    });
}

/**
 * Configura los enlaces que abren los modales de terminos y privacidad.
 */
function configurarModalesLegales() {
    const terminosLink = document.getElementById('terminos-link');
    const privacidadLink = document.getElementById('privacidad-link');

    if (terminosLink) {
        terminosLink.addEventListener('click', function(evento) {
            evento.preventDefault();
            abrirModalBootstrap('terminosModal');
        });
    }
    if (privacidadLink) {
        privacidadLink.addEventListener('click', function(evento) {
            evento.preventDefault();
            abrirModalBootstrap('privacidadModal');
        });
    }
}

/**
 * Configura la dependencia entre la seleccion de Sede y Carrera.
 */
function configurarSedeCarrera() {
    /** @type {HTMLSelectElement|null} */
    const sedeSelect = /** @type {HTMLSelectElement|null} */ (
        document.getElementById('sede-registro')
    );
    /** @type {HTMLSelectElement|null} */
    const carreraSelect = /** @type {HTMLSelectElement|null} */ (
        document.getElementById('carrera-registro')
    );

    if (sedeSelect && carreraSelect) {
        carreraSelect.disabled = !sedeSelect.value;
        sedeSelect.addEventListener('change', function() {
            if (this.value) {
                carreraSelect.disabled = false;
            } else {
                carreraSelect.disabled = true;
                carreraSelect.selectedIndex = 0;
            }
        });
    }
}

/**
 * Inicializa todos los componentes de la vista de inicio de sesion.
 */
export function inicializarInicioSesion() {
    configurarOverlay();
    configurarFormularioLogin();
    configurarRecuperacionContrasena();
    configurarModalesLegales();
    configurarSedeCarrera();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarInicioSesion);
} else {
    inicializarInicioSesion();
}
