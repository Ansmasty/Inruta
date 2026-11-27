let frases = [
    "Bienvenido a la comunidad InRuta.",
    "Tu viaje seguro comienza aquí: verifica siempre la patente antes de abordar.",
    "Conectando estudiantes, creando oportunidades en cada trayecto.",
    "Buena práctica: sé puntual en el estacionamiento acordado con tu conductor.",
    "Tu privacidad importa: tu teléfono y patente solo se comparten al confirmar el cupo.",
    "Movilidad sostenible: cada viaje compartido reduce la huella de CO2 de nuestra comunidad.",
    "Buena práctica: si no podrás asistir, cancela con anticipación para liberar el asiento.",
    "Recuerda confirmar tu llegada en la app al descender del vehículo.",
    "Comunidad segura: ante cualquier emergencia en ruta, cuentas con acceso directo al 133.",
    "El respeto y la buena convivencia son el motor de cada viaje en InRuta."
];

let fraseIndex = 0;
const fraseActual = document.getElementById('frase-actual');
if (fraseActual && frases.length > 0) {
    fraseActual.textContent = frases[0];
    fetch('/static/js/frases_inruta.json')
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
            if (data && Array.isArray(data.frases) && data.frases.length > 0) {
                frases = data.frases;
            }
        })
        .catch(() => {});

    setInterval(() => {
        fraseIndex = (fraseIndex + 1) % frases.length;
        fraseActual.textContent = frases[fraseIndex];
    }, 5500);
}


document.addEventListener('DOMContentLoaded', function() {
    // Mostrar/ocultar contraseña
    document.querySelectorAll('.toggle-password').forEach(function(toggle) {
        toggle.addEventListener('click', function() {
            const input = this.parentElement.querySelector('input[type="password"], input[type="text"]');
            if (input) {
                const type = input.type === 'password' ? 'text' : 'password';
                input.type = type;
                this.className = type === 'password' ? 'bx bx-show toggle-password' : 'bx bx-hide toggle-password';
            }
        });
    });

    // Avatar imagen desde localStorage aislado por usuario
    const avatarHeader = document.getElementById('avatar-header-img');
    if (avatarHeader) {
        const userKey = (avatarHeader.dataset.avatarUser || '').trim().toLowerCase();
        const storageKey = userKey ? `avatarImage_${userKey}` : 'avatarImage';
        const savedImage = localStorage.getItem(storageKey);
        if (savedImage) {
            avatarHeader.src = savedImage;
        }
    }
    // Tooltips Bootstrap
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.forEach(function (tooltipTriggerEl) {
        new bootstrap.Tooltip(tooltipTriggerEl);
    });

    const btnIrRegistro = document.getElementById('btn-ir-registro');
    if (btnIrRegistro) {
        btnIrRegistro.addEventListener('click', function() {
            if (window.innerWidth <= 800) {
            const overlay = document.getElementById('registro-overlay');
            if (overlay) {
                overlay.classList.add('left');
                document.getElementById('overlay-content-registro').style.display = 'none';
                document.getElementById('overlay-content-login').style.display = 'flex';
            }
            // Espera un instante para que el overlay se mueva antes de hacer scroll
            setTimeout(() => {
                window.scrollBy({ top: window.innerHeight, behavior: 'smooth' });
            }, 200); // 300ms suele ser suficiente para la transición
            }
        });
    }
});



function mostrarOverlayIzquierda() {
    overlay.classList.add('left');
    overlayContentRegistro.style.display = 'none';
    overlayContentLogin.style.display = 'flex';
}
function mostrarOverlayDerecha() {
    overlay.classList.remove('left');
    overlayContentRegistro.style.display = 'flex';
    overlayContentLogin.style.display = 'none';
}

// Cerrar cualquier modal de SweetAlert2 al salir o volver con el boton Atras (bfcache)
window.addEventListener('pagehide', function() {
    if (window.Swal && typeof window.Swal.close === 'function') {
        window.Swal.close();
    }
});

window.addEventListener('pageshow', function(evento) {
    if (window.Swal && typeof window.Swal.close === 'function') {
        window.Swal.close();
    }
    if (evento.persisted) {
        const formLogin = document.getElementById('form-login');
        if (formLogin instanceof HTMLFormElement) {
            formLogin.reset();
        }
    }
});

