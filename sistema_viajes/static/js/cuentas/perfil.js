/**
 * Gestion unificada de perfil: cambio de contrasena, eliminacion de cuenta
 * y actualizacion visual de avatar.
 */
import { peticionPost } from '../nucleo/http.js';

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
 * Inicializa la solicitud de cambio de contrasena institucional.
 */
function configurarCambioContrasena() {
    const botonCambiar = document.getElementById('cambiar-password');
    if (!botonCambiar) {
        return;
    }

    const urlCambio = (
        document.body.dataset.urlCambiarContrasena
        || botonCambiar.dataset.url
        || '/cambiar-contrasena/'
    );

    botonCambiar.addEventListener('click', async function() {
        botonCambiar.disabled = true;
        try {
            const respuesta = await peticionPost(urlCambio, null);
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
                text: 'No se pudo enviar la solicitud.',
                icon: 'error',
                confirmButtonText: 'OK'
            });
        } finally {
            botonCambiar.disabled = false;
        }
    });
}

/**
 * Configura la eliminacion de cuenta institucional con confirmacion y redireccion.
 */
function configurarEliminacionCuenta() {
    const formEliminar = document.getElementById('form-eliminar-cuenta');
    if (!formEliminar) {
        return;
    }

    const urlEliminar = (
        document.body.dataset.urlEliminarCuenta
        || formEliminar.action
        || '/eliminar-cuenta/'
    );
    const urlRedireccion = (
        document.body.dataset.urlInicioSesion
        || '/'
    );

    formEliminar.addEventListener('submit', async function(evento) {
        evento.preventDefault();
        const formData = new FormData(formEliminar);

        try {
            const respuesta = await peticionPost(urlEliminar, formData);
            const datos = await respuesta.json();

            if (datos.success) {
                await mostrarAlerta({
                    title: 'Éxito',
                    text: `${datos.message}, ahora serás redirigido a la página de inicio de sesión`,
                    icon: 'success',
                    confirmButtonText: 'OK'
                });
                window.location.href = urlRedireccion;
            } else {
                await mostrarAlerta({
                    title: 'Error',
                    text: datos.message,
                    icon: 'error',
                    confirmButtonText: 'OK'
                });
            }
        } catch {
            await mostrarAlerta({
                title: 'Error',
                text: 'Ocurrió un error al procesar la solicitud. Inténtalo nuevamente.',
                icon: 'error',
                confirmButtonText: 'OK'
            });
        }
    });
}

/**
 * Configura la carga y persistencia local del avatar de perfil de usuario.
 */
function configurarAvatarPerfil() {
    const changeAvatarBtn = document.getElementById('change-avatar');
    const avatarUpload = document.getElementById('avatar-upload');
    const avatarImg = document.getElementById('perfil-avatar-img');

    if (!changeAvatarBtn || !avatarUpload || !avatarImg) {
        return;
    }

    const imagenGuardada = localStorage.getItem('avatarImage');
    if (imagenGuardada) {
        avatarImg.src = imagenGuardada;
    }

    changeAvatarBtn.addEventListener('click', () => {
        avatarUpload.click();
    });

    avatarUpload.addEventListener('change', (evento) => {
        const archivo = evento.target.files && evento.target.files[0];
        if (archivo) {
            const lector = new FileReader();
            lector.onload = (e) => {
                avatarImg.src = e.target.result;
                localStorage.setItem('avatarImage', e.target.result);
            };
            lector.readAsDataURL(archivo);
        }
    });
}

/**
 * Inicializa todos los componentes de perfil de usuario.
 */
export function inicializarPerfilUsuario() {
    configurarCambioContrasena();
    configurarEliminacionCuenta();
    configurarAvatarPerfil();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarPerfilUsuario);
} else {
    inicializarPerfilUsuario();
}

