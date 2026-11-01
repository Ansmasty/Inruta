// @ts-check
/**
 * Controlador para el registro institucional de usuarios.
 */
import { peticionPost } from '../nucleo/http.js';
import { abrirModalBootstrap } from '../navegacion/menu_desplegable.js';

/**
 * Muestra alertas con SweetAlert2 si esta disponible o alert de respaldo.
 * @param {object} opciones
 */
function mostrarAlerta(opciones) {
    if (window.Swal && typeof window.Swal.fire === 'function') {
        return window.Swal.fire(opciones);
    }
    window.alert(opciones.text || opciones.title || '');
    return Promise.resolve();
}

/**
 * Configura el envio AJAX del formulario de registro institucional.
 */
function configurarFormularioRegistro() {
    const formRegistro = document.getElementById('form-registro');
    if (!formRegistro) {
        return;
    }

    const urlRegistro = (
        document.body.dataset.urlRegistro
        || formRegistro.action
        || '/registrar-usuario/'
    );

    formRegistro.addEventListener('submit', async function(evento) {
        evento.preventDefault();
        const formData = new FormData(formRegistro);

        const submitBtn = formRegistro.querySelector('button[type="submit"]');
        const textoOriginal = submitBtn ? submitBtn.textContent : '';
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Procesando...';
        }

        try {
            const respuesta = await peticionPost(urlRegistro, formData);
            /** @type {any} */
            let datos = null;
            try {
                datos = await respuesta.json();
            } catch {
                datos = null;
            }

            if (respuesta.ok && datos && datos.success) {
                window.scrollTo({ top: 0, behavior: 'smooth' });
                await mostrarAlerta({
                    title: '¡Registro exitoso!',
                    text: datos.message || 'Te enviamos un correo para verificar tu cuenta.',
                    icon: 'success',
                    confirmButtonText: 'OK'
                });

                const formLogin = document.getElementById('form-login');
                if (formLogin) {
                    formLogin.reset();
                }
                formRegistro.reset();

                const overlay = document.getElementById('registro-overlay');
                if (overlay) {
                    overlay.classList.remove('left');
                    const overlayContentRegistro = document.getElementById(
                        'overlay-content-registro'
                    );
                    const overlayContentLogin = document.getElementById(
                        'overlay-content-login'
                    );
                    if (overlayContentRegistro) {
                        overlayContentRegistro.style.display = 'flex';
                    }
                    if (overlayContentLogin) {
                        overlayContentLogin.style.display = 'none';
                    }
                }
            } else {
                const mensaje = (datos && datos.message)
                    ? datos.message
                    : 'Ocurrió un error en el registro.';
                await mostrarAlerta({
                    title: 'Error',
                    text: mensaje,
                    icon: 'error',
                    confirmButtonText: 'OK'
                });
            }
        } catch {
            await mostrarAlerta({
                title: 'Error de conexión',
                text: 'No se pudo completar el registro. Inténtalo nuevamente.',
                icon: 'error',
                confirmButtonText: 'OK'
            });
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = textoOriginal;
            }
        }
    });
}

/**
 * Configura los enlaces a terminos y condiciones y politicas de privacidad.
 */
function configurarModalesRegistro() {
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
 * Inicializa los controladores de la vista de registro.
 */
export function inicializarRegistro() {
    configurarFormularioRegistro();
    configurarModalesRegistro();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarRegistro);
} else {
    inicializarRegistro();
}

