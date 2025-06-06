document.addEventListener('DOMContentLoaded', function() {
    const notificacionesBtn = document.getElementById('notificaciones-btn');
    const alertasDropdown = document.getElementById('alertas-dropdown');
    const alertasBody = document.getElementById('alertas-body');
    const alertasBadge = document.getElementById('alertas-badge');
    const cerrarAlertas = document.getElementById('cerrar-alertas');
    
    // Función para cargar el conteo de alertas no leídas
    function cargarConteoAlertas() {
        fetch('/alertas/contar/')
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
    
    // Función para cargar las alertas
    function cargarAlertas() {
        alertasBody.innerHTML = '<div class="alerta-loading">Cargando...</div>';
        
        fetch('/alertas/')
            .then(response => response.json())
            .then(data => {
                alertasBody.innerHTML = '';
                
                if (data.alertas.length === 0) {
                    alertasBody.innerHTML = '<div class="alerta-vacia">No tienes notificaciones</div>';
                    return;
                }
                
                data.alertas.forEach(alerta => {
                    const alertaElement = document.createElement('div');
                    alertaElement.className = 'alerta-item';
                    if (!alerta.leida) {
                        alertaElement.classList.add('no-leida');
                    }
                    
                    let iconoTipo = '';
                    switch(alerta.tipo) {
                        case 'nuevo_viaje':
                            iconoTipo = '<i class="bx bx-car"></i> ';
                            break;
                        case 'viaje_activado':
                            iconoTipo = '<i class="bx bx-check-circle"></i> ';
                            break;
                        case 'viaje_desactivado':
                            iconoTipo = '<i class="bx bx-x-circle"></i> ';
                            break;
                        case 'cupo_reservado':
                            iconoTipo = '<i class="bx bx-user-plus"></i> ';
                            break;
                        case 'sistema':
                            iconoTipo = '<i class="bx bx-bell"></i> ';
                            break;
                    }
                    
                    alertaElement.innerHTML = `
                        <div class="alerta-titulo">${iconoTipo}${alerta.titulo}</div>
                        <div class="alerta-mensaje">${alerta.mensaje}</div>
                        <div class="alerta-fecha">${alerta.fecha_creacion}</div>
                    `;
                    
                    alertasBody.appendChild(alertaElement);
                });
                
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