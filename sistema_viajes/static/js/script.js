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
    document.querySelectorAll('.toggle-password').forEach(function(toggle) {
        toggle.addEventListener('click', function() {
            // Busca el input anterior al icono dentro del mismo input-box
            const input = this.parentElement.querySelector('input[type="password"], input[type="text"]');
            if (input) {
                const type = input.type === 'password' ? 'text' : 'password';
                input.type = type;
                this.className = type === 'password' ? 'bx bx-show toggle-password' : 'bx bx-hide toggle-password';
            }
        });
    });
});


document.addEventListener('DOMContentLoaded', function() {
    const avatarHeader = document.getElementById('avatar-header-img');
    const savedImage = localStorage.getItem('avatarImage');
    if (avatarHeader && savedImage) {
        avatarHeader.src = savedImage;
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