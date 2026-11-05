document.addEventListener('DOMContentLoaded', function() {
    const notificacionesBtn = document.getElementById('notificaciones-btn');
    const alertasDropdown = document.getElementById('alertas-dropdown');
    const alertasBody = document.getElementById('alertas-body');
    const alertasBadge = document.getElementById('alertas-badge');
    const cerrarAlertas = document.getElementById('cerrar-alertas');

    if (!notificacionesBtn || !alertasDropdown || !alertasBody || !alertasBadge) {
        return;
    }

    /**
     * Mapa que asocia cada tipo de alerta con su clase CSS de icono Boxicons.
     * @type {Record<string, string>}
     */
    const MAPA_ICONOS = {
        nuevo_viaje: 'bx bx-car',
        viaje_activado: 'bx bx-check-circle',
        viaje_desactivado: 'bx bx-x-circle',
        cupo_reservado: 'bx bx-user-plus',
        sistema: 'bx bx-bell'
    };
    
    /**
     * Carga el conteo de alertas no leidas desde el servidor y actualiza el badge.
     *
     * @returns {void}
     */
    function cargarConteoAlertas() {
        const urlContar = (
            document.body.dataset.urlAlertasContar || '/alertas/contar/'
        );
        fetch(urlContar)
            .then(response => response.json())
            .then(data => {
                if (data.no_leidas_count > 0) {
                    alertasBadge.textContent = data.no_leidas_count;
                    alertasBadge.style.display = 'block';
                } else {
                    alertasBadge.style.display = 'none';
                }
            });
    }
    
    /**
     * Carga las alertas desde el servidor y las renderiza de forma segura
     * en el contenedor del menu desplegable utilizando nodos del DOM.
     *
     * @returns {void}
     */
    function cargarAlertas() {
        const elementoCargando = document.createElement('div');
        elementoCargando.className = 'alerta-loading';
        elementoCargando.textContent = 'Cargando...';
        alertasBody.replaceChildren(elementoCargando);
        
        const urlAlertas = document.body.dataset.urlAlertas || '/alertas/';
        fetch(urlAlertas)
            .then(response => response.json())
            .then(data => {
                if (!data.alertas || data.alertas.length === 0) {
                    const elementoVacio = document.createElement('div');
                    elementoVacio.className = 'alerta-vacia';
                    elementoVacio.textContent = 'No tienes notificaciones';
                    alertasBody.replaceChildren(elementoVacio);
                    return;
                }
                
                const elementosAlertas = data.alertas.map(alerta => {
                    const alertaElement = document.createElement('div');
                    alertaElement.className = 'alerta-item';
                    if (!alerta.leida) {
                        alertaElement.classList.add('no-leida');
                    }
                    
                    const tituloElement = document.createElement('div');
                    tituloElement.className = 'alerta-titulo';
                    
                    const claseIcono = MAPA_ICONOS[alerta.tipo] || '';
                    if (claseIcono) {
                        const icono = document.createElement('i');
                        claseIcono.split(' ').forEach(cls => icono.classList.add(cls));
                        tituloElement.appendChild(icono);
                        tituloElement.appendChild(document.createTextNode(' '));
                    }
                    tituloElement.appendChild(document.createTextNode(alerta.titulo || ''));
                    
                    const mensajeElement = document.createElement('div');
                    mensajeElement.className = 'alerta-mensaje';
                    mensajeElement.textContent = alerta.mensaje || '';
                    
                    const fechaElement = document.createElement('div');
                    fechaElement.className = 'alerta-fecha';
                    fechaElement.textContent = alerta.fecha_creacion || '';
                    
                    alertaElement.appendChild(tituloElement);
                    alertaElement.appendChild(mensajeElement);
                    alertaElement.appendChild(fechaElement);
                    
                    return alertaElement;
                });
                
                alertasBody.replaceChildren(...elementosAlertas);
                
                // Actualizar el badge después de cargar
                cargarConteoAlertas();
            });
    }
    
    // Cargar conteo de alertas al cargar la página
    cargarConteoAlertas();
    
    // Configurar el botón de notificaciones
    notificacionesBtn.addEventListener('click', function(e) {
        e.stopPropagation();
        
        if (alertasDropdown.style.display === 'block') {
            alertasDropdown.style.display = 'none';
        } else {
            alertasDropdown.style.display = 'block';
            cargarAlertas();
        }
    });
    
    // Cerrar el dropdown al hacer clic en el botón de cerrar
    cerrarAlertas.addEventListener('click', function(e) {
        e.stopPropagation();
        alertasDropdown.style.display = 'none';
    });
    
    // Cerrar el dropdown al hacer clic fuera de él
    document.addEventListener('click', function(e) {
        if (!alertasDropdown.contains(e.target) && e.target !== notificacionesBtn) {
            alertasDropdown.style.display = 'none';
        }
    });
    
    // Refrescar el conteo de alertas cada minuto
    setInterval(cargarConteoAlertas, 60000);
});

/**
 * Detecta y despliega alertas de validacion del servidor pasadas mediante data-error.
 * @returns {void}
 */
function inicializarAlertasServidor() {
    const elementoConError = (
        (document.body && document.body.dataset && document.body.dataset.error)
            ? document.body
            : document.querySelector('[data-error]')
    );
    if (!elementoConError) {
        return;
    }

    const errorMensaje = (
        elementoConError.getAttribute('data-error')
        || (elementoConError instanceof HTMLElement ? elementoConError.dataset.error : '')
    );
    if (!errorMensaje) {
        return;
    }

    if (window.Swal && typeof window.Swal.fire === 'function') {
        window.Swal.fire({
            icon: 'error',
            title: 'Error de validación',
            text: errorMensaje,
            confirmButtonColor: '#d33',
        });
    } else if (typeof window.mostrarAlerta === 'function') {
        window.mostrarAlerta('error', 'Error de validación', errorMensaje);
    } else {
        window.alert(errorMensaje);
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarAlertasServidor);
} else {
    inicializarAlertasServidor();
}

