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