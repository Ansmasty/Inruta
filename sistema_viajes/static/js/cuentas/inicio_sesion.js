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
 * @property {boolean} [showConfirmButton] - Mostrar boton de confirmacion.
 * @property {number} [timer] - Tiempo en milisegundos para cerrar automaticamente.
 * @property {boolean} [allowOutsideClick] - Permitir cerrar al hacer click fuera.
 * @property {boolean} [allowEscapeKey] - Permitir cerrar con la tecla Escape.
 * @property {boolean} [allowEnterKey] - Permitir cerrar con la tecla Enter.
 */
import { peticionPost } from '../nucleo/http.js';
import { abrirModalBootstrap } from '../navegacion/menu_desplegable.js';

/**
 * Muestra alertas con SweetAlert2 si esta disponible o alert de respaldo.
 * @param {OpcionesAlerta|string} opciones - Parametros de visualizacion o icono.
 * @param {string} [titulo] - Titulo de la alerta si se pasa posicional.
 * @param {string} [texto] - Cuerpo textual de la alerta si se pasa posicional.
 * @returns {Promise<any>}
 */
function mostrarAlerta(opciones, titulo, texto) {
    /** @type {OpcionesAlerta} */
    const config = typeof opciones === 'string'
        ? {
            icon: /** @type {'success'|'error'|'warning'|'info'|'question'} */ (opciones),
            title: titulo || '',
            text: texto || '',
            confirmButtonText: 'OK'
        }
        : opciones;

    // @ts-ignore
    if (window.Swal && typeof window.Swal.fire === 'function') {
        // @ts-ignore
        if (typeof window.Swal.isVisible === 'function' && window.Swal.isVisible()) {
            // @ts-ignore
            window.Swal.close();
        }
        // @ts-ignore
        return window.Swal.fire(config);
    }
    window.alert(config.text || config.title || '');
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
            /** @type {any} */
            let datos;
            try {
                datos = await respuesta.json();
            } catch (err) {
                await mostrarAlerta(
                    'error',
                    'Error del servidor',
                    'Ocurrió un error inesperado en el servidor.'
                );
                return;
            }

            if (!respuesta.ok || !datos.success) {
                await mostrarAlerta(
                    'error',
                    'Error',
                    datos.message || 'Error en la petición.'
                );
                return;
            }

            formLogin.reset();
            await mostrarAlerta({
                title: 'Éxito',
                text: 'Inicio de sesión exitoso, ahora serás redirigido a la pagina principal',
                icon: 'success',
                showConfirmButton: false,
                timer: 1200,
                allowOutsideClick: false,
                allowEscapeKey: false,
                allowEnterKey: false
            });

            if (datos.tipo_usuario === 'Conductor') {
                window.location.href = urlConductor;
            } else if (datos.tipo_usuario === 'Pasajero') {
                window.location.href = urlPasajero;
            }
        } catch {
            await mostrarAlerta(
                'error',
                'Error',
                'Ups! ocurrió un error, intentalo nuevamente.'
            );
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
            /** @type {any} */
            let datos;
            try {
                datos = await respuesta.json();
            } catch (err) {
                await mostrarAlerta(
                    'error',
                    'Error del servidor',
                    'Ocurrió un error inesperado en el servidor.'
                );
                return;
            }

            if (!respuesta.ok || !datos.success) {
                await mostrarAlerta(
                    'error',
                    'No fue posible continuar',
                    datos.message || 'Error en la petición.'
                );
                return;
            }

            await mostrarAlerta({
                title: 'Solicitud enviada',
                text: datos.message,
                icon: 'success',
                confirmButtonText: 'OK'
            });
        } catch {
            await mostrarAlerta(
                'error',
                'Error',
                'No se pudo procesar la solicitud.'
            );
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
        const opcionInicial = carreraSelect.options[0];
        const actualizarEstado = () => {
            const tieneSede = Boolean(sedeSelect.value);
            carreraSelect.disabled = !tieneSede;
            if (opcionInicial) {
                opcionInicial.textContent = tieneSede
                    ? 'Selecciona tu carrera'
                    : 'Selecciona primero una sede';
            }
        };
        actualizarEstado();
        sedeSelect.addEventListener('change', function() {
            if (!this.value) {
                carreraSelect.selectedIndex = 0;
            }
            actualizarEstado();
        });
    }
}

/**
 * Configura el descarte y temporizador de alertas de sesion en el DOM.
 * Evita la acumulacion visual y descarta automaticamente tras unos segundos.
 */
function configurarAlertasSesion() {
    const contenedorAlertas = document.querySelectorAll('.alert');
    if (contenedorAlertas.length > 1) {
        // En caso de coexistir multiples alertas, conservar unicamente la ultima
        contenedorAlertas.forEach((alerta, indice) => {
            if (indice < contenedorAlertas.length - 1) {
                alerta.remove();
            }
        });
    }

    const alertasActivas = document.querySelectorAll('.alert');
    alertasActivas.forEach((alerta) => {
        setTimeout(() => {
            alerta.classList.remove('show');
            setTimeout(() => {
                alerta.remove();
            }, 300);
        }, 6000);
    });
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
    configurarAlertasSesion();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarInicioSesion);
} else {
    inicializarInicioSesion();
}
