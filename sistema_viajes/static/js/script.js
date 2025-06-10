const frases = [
    "Bienvenido a la comunidad BugBuster.",
    "Tu viaje seguro comienza aquí.",
    "Conectando estudiantes, creando oportunidades."
    // ...puedes cargar dinámicamente desde un JSON más adelante
];

let fraseIndex = 0;
const fraseActual = document.getElementById('frase-actual');
if (fraseActual && frases.length > 0) {
    fraseActual.textContent = frases[0];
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

    // Avatar imagen desde localStorage
    const avatarHeader = document.getElementById('avatar-header-img');
    const savedImage = localStorage.getItem('avatarImage');
    if (avatarHeader && savedImage) {
        avatarHeader.src = savedImage;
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

document.querySelector('form').addEventListener('submit', function(e) {
    e.preventDefault();

    // Simulación de validación (puedes mejorarla luego)
    const pass1 = document.getElementById('nueva-contrasena').value;
    const pass2 = document.getElementById('confirmar-contrasena').value;

    if (pass1 !== pass2) {
        Swal.fire({
            icon: 'error',
            title: 'Las contraseñas no coinciden',
            text: 'Por favor, verifica que ambas contraseñas sean iguales.',
            confirmButtonColor: '#dc3545'
        });
        return;
    }

    // Simulación de éxito
    Swal.fire({
        icon: 'success',
        title: 'Contraseña cambiada',
        text: 'Tu contraseña se ha cambiado exitosamente.',
        confirmButtonColor: '#dc3545'
    }).then(() => {
        window.location.href = "{% url '' %}";
    });
});

