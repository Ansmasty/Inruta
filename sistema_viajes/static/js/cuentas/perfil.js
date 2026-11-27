// @ts-check
/**
 * Gestion unificada de perfil: cambio de contrasena, eliminacion de cuenta,
 * edicion de datos personales y actualizacion visual de avatar.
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
 * Genera un Data URL SVG circular con las iniciales del usuario como respaldo.
 * @param {string} nombre
 * @returns {string}
 */
function generarAvatarIniciales(nombre) {
    const limpio = (nombre || 'Usuario').trim();
    const partes = limpio.split(/\s+/).filter(Boolean);
    let iniciales = 'IN';
    if (partes.length >= 2) {
        iniciales = (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
    } else if (partes.length === 1) {
        iniciales = partes[0].slice(0, 2).toUpperCase();
    }
    const svg = (
        `<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120" viewBox="0 0 120 120">` +
        `<rect width="120" height="120" rx="60" fill="#dc3545"/>` +
        `<text x="50%" y="54%" dominant-baseline="middle" text-anchor="middle" ` +
        `fill="#ffffff" font-family="Inter, Arial, sans-serif" font-size="44" font-weight="700">` +
        `${iniciales}</text></svg>`
    );
    return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

/**
 * Obtiene la clave de localStorage aislada por username.
 * @param {string} username
 * @returns {string}
 */
function obtenerClaveAvatar(username) {
    const limpio = (username || '').trim().toLowerCase();
    return limpio ? `avatarImage_${limpio}` : 'avatarImage';
}

/**
 * Hidrata todos los avatares presentes en la vista (header, perfil y cards).
 */
export function aplicarAvataresDinamicos() {
    const elementos = document.querySelectorAll(
        '#avatar-header-img, #perfil-avatar-img, .avatar-dinamico'
    );
    elementos.forEach((el) => {
        if (!(el instanceof HTMLImageElement)) {
            return;
        }
        const username = el.dataset.avatarUser || '';
        const nombre = el.dataset.avatarNombre || username || 'IN';
        const clave = obtenerClaveAvatar(username);
        const imagenGuardada = localStorage.getItem(clave);

        if (imagenGuardada) {
            el.src = imagenGuardada;
        } else if (el.classList.contains('avatar-dinamico')) {
            el.src = generarAvatarIniciales(nombre);
        }
    });
}

/**
 * Redimensiona y comprime cualquier imagen a un cuadrado de 256x256 JPEG
 * (~15 KB) para evitar errores de cuota (QuotaExceededError) en localStorage.
 * @param {File} archivo
 * @returns {Promise<string>}
 */
function comprimirImagenAvatar(archivo) {
    return new Promise((resolve, reject) => {
        const lector = new FileReader();
        lector.onerror = () => reject(new Error('No se pudo leer la imagen.'));
        lector.onload = (e) => {
            const origen = e.target && typeof e.target.result === 'string'
                ? e.target.result
                : '';
            if (!origen) {
                reject(new Error('Imagen vacía.'));
                return;
            }
            const img = new Image();
            img.onerror = () => reject(new Error('Formato de imagen no soportado.'));
            img.onload = () => {
                const tamano = 256;
                const canvas = document.createElement('canvas');
                canvas.width = tamano;
                canvas.height = tamano;
                const ctx = canvas.getContext('2d');
                if (!ctx) {
                    resolve(origen);
                    return;
                }
                // Recorte centrado cuadrado (center-crop)
                const ladoMenor = Math.min(img.width, img.height);
                const sx = (img.width - ladoMenor) / 2;
                const sy = (img.height - ladoMenor) / 2;
                ctx.drawImage(
                    img, sx, sy, ladoMenor, ladoMenor, 0, 0, tamano, tamano
                );
                resolve(canvas.toDataURL('image/jpeg', 0.85));
            };
            img.src = origen;
        };
        lector.readAsDataURL(archivo);
    });
}

/**
 * Configura la carga, compresion y persistencia local del avatar aislada por usuario.
 */
function configurarAvatarPerfil() {
    aplicarAvataresDinamicos();

    const changeAvatarBtn = document.getElementById('change-avatar');
    const avatarUpload = /** @type {HTMLInputElement | null} */ (
        document.getElementById('avatar-upload')
    );
    const avatarImg = /** @type {HTMLImageElement | null} */ (
        document.getElementById('perfil-avatar-img')
    );

    if (!changeAvatarBtn || !avatarUpload || !avatarImg) {
        return;
    }

    const usernameActual = avatarImg.dataset.avatarUser || '';
    const claveUsuario = obtenerClaveAvatar(usernameActual);

    changeAvatarBtn.addEventListener('click', () => {
        avatarUpload.click();
    });

    avatarUpload.addEventListener('change', async (evento) => {
        const target = /** @type {HTMLInputElement | null} */ (evento.target);
        const archivo = target && target.files && target.files[0];
        if (!archivo) {
            return;
        }
        try {
            const dataUrlComprimido = await comprimirImagenAvatar(archivo);
            avatarImg.src = dataUrlComprimido;
            localStorage.setItem(claveUsuario, dataUrlComprimido);
            aplicarAvataresDinamicos();
        } catch {
            await mostrarAlerta({
                title: 'Imagen no compatible',
                text: 'Por favor selecciona una imagen en formato JPG, PNG o WebP.',
                icon: 'warning',
                confirmButtonText: 'OK',
            });
        }
    });
}

/**
 * Configura la edicion del perfil institucional con envio AJAX y retroalimentacion.
 */
function configurarFormularioEdicionPerfil() {
    /** @type {HTMLFormElement | null} */
    const formPerfil = (
        /** @type {HTMLFormElement | null} */ (
            document.getElementById('form-editar-perfil')
        ) ||
        /** @type {HTMLFormElement | null} */ (
            document.getElementById('form-registro')
        )
    );
    if (!formPerfil) {
        return;
    }
    
    // Blindaje en tiempo real: telefono estrictamente numerico (max 9 digitos)
    const inputTelefono = /** @type {HTMLInputElement | null} */ (
        formPerfil.querySelector('#telefono')
    );
    if (inputTelefono) {
        const teclasPermitidas = new Set([
            'Backspace', 'Delete', 'Tab', 'Escape', 'Enter',
            'ArrowLeft', 'ArrowRight', 'Home', 'End',
        ]);
        inputTelefono.addEventListener('keydown', (e) => {
            if (teclasPermitidas.has(e.key) || e.ctrlKey || e.metaKey) {
                return;
            }
            if (!/^[0-9]$/.test(e.key)) {
                e.preventDefault();
            }
        });
        inputTelefono.addEventListener('input', () => {
            const limpio = inputTelefono.value.replace(/\D/g, '').slice(0, 9);
            if (inputTelefono.value !== limpio) {
                inputTelefono.value = limpio;
            }
        });
    }

    // Blindaje de descripcion de vehiculo (max 40 chars, sin saltos de linea)
    const inputVehiculo = /** @type {HTMLTextAreaElement | null} */ (
        formPerfil.querySelector('#vehiculo')
    );
    if (inputVehiculo) {
        inputVehiculo.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
            }
        });
        inputVehiculo.addEventListener('input', () => {
            const sinSaltos = inputVehiculo.value.replace(/[\r\n]+/g, ' ').slice(0, 40);
            if (inputVehiculo.value !== sinSaltos) {
                inputVehiculo.value = sinSaltos;
            }
        });
    }

    let urlEdicion = (
        formPerfil.getAttribute('action')
        || document.body.dataset.urlEditar
        || (window.location.pathname.includes('conductor')
            ? '/editar-conductor/'
            : '/editar-pasajero/')
    );
    if (urlEdicion.includes('/editar_usuario_conductor/')) {
        urlEdicion = '/editar-conductor/';
    } else if (urlEdicion.includes('/editar_usuario_pasajero/')) {
        urlEdicion = '/editar-pasajero/';
    }

    formPerfil.addEventListener('submit', async function(evento) {
        evento.preventDefault();
        const botonGuardar = formPerfil.querySelector('button[type="submit"]');
        if (botonGuardar) {
            botonGuardar.setAttribute('disabled', 'true');
        }

        const formData = new FormData(formPerfil);
        const telCrudo = String(formData.get('telefono') || '').trim();
        if (telCrudo) {
            // Deja solo digitos y asegura el prefijo 569 para enlaces wa.me
            let soloDigitos = telCrudo.replace(/\D/g, '');
            if (soloDigitos.length === 8) {
                soloDigitos = `569${soloDigitos}`;
            } else if (soloDigitos.length === 9 && soloDigitos.startsWith('9')) {
                soloDigitos = `56${soloDigitos}`;
            } else if (!soloDigitos.startsWith('56') && soloDigitos.length > 0) {
                soloDigitos = `56${soloDigitos}`;
            }
            formData.set('telefono', soloDigitos);
        }
        try {
            const respuesta = await peticionPost(urlEdicion, formData);
            /** @type {any} */
            let datos = null;
            try {
                datos = await respuesta.json();
            } catch {
                datos = null;
            }

            if (respuesta.ok && datos && datos.success) {
                await mostrarAlerta({
                    title: 'Éxito',
                    text: datos.message || 'Perfil actualizado exitosamente',
                    icon: 'success',
                    confirmButtonText: 'OK',
                });
                window.location.reload();
            } else {
                const mensajeError = (datos && datos.message)
                    ? datos.message
                    : 'No fue posible actualizar el perfil. Revisa los datos.';
                await mostrarAlerta({
                    title: 'Error',
                    text: mensajeError,
                    icon: 'error',
                    confirmButtonText: 'OK',
                });
            }
        } catch {
            await mostrarAlerta({
                title: 'Error',
                text: 'Error de conexión. Inténtalo nuevamente.',
                icon: 'error',
                confirmButtonText: 'OK',
            });
        } finally {
            if (botonGuardar) {
                botonGuardar.removeAttribute('disabled');
            }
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
    configurarFormularioEdicionPerfil();
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarPerfilUsuario);
} else {
    inicializarPerfilUsuario();
}

