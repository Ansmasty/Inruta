// @ts-check
/**
 * Controlador modular para el restablecimiento de contrasena de usuarios.
 */
import { obtenerTokenCsrf } from '../nucleo/csrf.js';

/**
 * Configura la alternancia visual (mostrar/ocultar) para campos de contrasena.
 * @returns {void}
 */
export function configurarTogglePassword() {
    document.querySelectorAll('.toggle-password').forEach((icono) => {
        if (icono.getAttribute('data-toggle-iniciado')) {
            return;
        }
        icono.setAttribute('data-toggle-iniciado', 'true');

        icono.addEventListener('click', function() {
            /** @type {HTMLInputElement|null|undefined} */
            const input = this.parentElement?.querySelector('input');
            if (!input) {
                return;
            }
            const esPassword = input.type === 'password';
            input.type = esPassword ? 'text' : 'password';
            this.classList.toggle('bx-show', !esPassword);
            this.classList.toggle('bx-hide', esPassword);
        });
    });
}

/**
 * Configura el envio AJAX del formulario de recuperacion de contrasena.
 * @returns {void}
 */
export function configurarFormularioRecuperacion() {
    /** @type {HTMLFormElement|null} */
    const formulario = document.querySelector('#form-recuperar')
        || document.querySelector('form');
    if (!formulario) {
        return;
    }

    const urlDestino = formulario.action || window.location.pathname;
    const urlLogin = formulario.dataset.urlLogin || '/';

    formulario.addEventListener('submit', function(evento) {
        evento.preventDefault();

        const tokenCsrf = (
            obtenerTokenCsrf()
            || /** @type {HTMLInputElement|null} */ (
                formulario.querySelector('input[name="csrfmiddlewaretoken"]')
            )?.value
            || ''
        );

        const formData = new FormData(formulario);
        if (tokenCsrf && !formData.has('csrfmiddlewaretoken')) {
            formData.append('csrfmiddlewaretoken', tokenCsrf);
        }

        const botonSubmit = formulario.querySelector('button[type="submit"]');
        if (botonSubmit instanceof HTMLButtonElement) {
            botonSubmit.disabled = true;
        }

        fetch(urlDestino, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                ...(tokenCsrf ? { 'X-CSRFToken': tokenCsrf } : {})
            }
        })
            .then((respuesta) => {
                return respuesta.json().then((datos) => ({
                    ok: respuesta.ok,
                    datos: datos
                })).catch(() => ({
                    ok: respuesta.ok,
                    datos: {
                        success: false,
                        message: 'Error al interpretar la respuesta del servidor.'
                    }
                }));
            })
            .then(({ ok, datos }) => {
                if (ok && datos && datos.success) {
                    // @ts-ignore
                    if (window.Swal && typeof window.Swal.fire === 'function') {
                        // @ts-ignore
                        window.Swal.fire({
                            title: '¡Contraseña actualizada!',
                            text: (
                                datos.message
                                || 'Tu contraseña ha sido cambiada exitosamente.'
                            ),
                            icon: 'success',
                            confirmButtonColor: '#198754',
                            confirmButtonText: 'Iniciar sesión'
                        }).then(() => {
                            window.location.href = urlLogin;
                        });
                    } else {
                        window.alert(
                            datos.message
                            || 'Contraseña actualizada correctamente.'
                        );
                        window.location.href = urlLogin;
                    }
                } else {
                    const mensajeError = (
                        (datos && datos.message)
                        || 'No fue posible cambiar la contraseña.'
                    );
                    // @ts-ignore
                    if (window.Swal && typeof window.Swal.fire === 'function') {
                        // @ts-ignore
                        window.Swal.fire({
                            title: 'Error',
                            text: mensajeError,
                            icon: 'error',
                            confirmButtonColor: '#dc3545',
                            confirmButtonText: 'Entendido'
                        });
                    } else {
                        window.alert(mensajeError);
                    }
                }
            })
            .catch(() => {
                const mensajeFallo = (
                    'Hubo un problema de conexión con el servidor. '
                    + 'Por favor, inténtalo nuevamente.'
                );
                // @ts-ignore
                if (window.Swal && typeof window.Swal.fire === 'function') {
                    // @ts-ignore
                    window.Swal.fire({
                        title: 'Error de conexión',
                        text: mensajeFallo,
                        icon: 'error',
                        confirmButtonColor: '#dc3545'
                    });
                } else {
                    window.alert(mensajeFallo);
                }
            })
            .finally(() => {
                if (botonSubmit instanceof HTMLButtonElement) {
                    botonSubmit.disabled = false;
                }
            });
    });
}

/**
 * Inicializa los componentes de la vista de recuperacion.
 * @returns {void}
 */
export function inicializarRecuperacion() {
    configurarTogglePassword();
    configurarFormularioRecuperacion();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarRecuperacion);
} else {
    inicializarRecuperacion();
}

