document.addEventListener('DOMContentLoaded', () => {
    const config = document.getElementById('config-seguimiento');
    if (!config) return;

    const CSRF_TOKEN = config.dataset.csrf;
    const ORIGEN = config.dataset.origen;
    const DESTINO = config.dataset.destino;
    const PATENTE_REAL = config.dataset.patenteReal;
    const PATENTE_OFUSCADA = config.dataset.patenteOfuscada;
    const URL_HOME = config.dataset.urlHome;
    const URL_CONFIRMAR_LLEGADA = config.dataset.urlConfirmarLlegada;
    const URL_CANCELAR_RESERVA = config.dataset.urlCancelarReserva;

    const coordsOrigen = typeof obtenerCoordenadaMapaInRuta === 'function'
        ? obtenerCoordenadaMapaInRuta(ORIGEN, true)
        : [-36.7820, -73.0755];
    const coordsDestino = typeof obtenerCoordenadaMapaInRuta === 'function'
        ? obtenerCoordenadaMapaInRuta(DESTINO, false)
        : [-36.8270, -73.0503];

    const mapa = L.map(
        document.getElementById('mapa-viaje') ? 'mapa-viaje' : 'mapa-seguimiento'
    ).setView(coordsOrigen, 12);
    L.tileLayer('https://tile.openstreetmap.de/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 18,
        referrerPolicy: 'no-referrer-when-downgrade'
    }).addTo(mapa);

    const iconoOrigen = typeof crearIconoMapaInRuta === 'function'
        ? crearIconoMapaInRuta('origen')
        : undefined;
    const iconoDestino = typeof crearIconoMapaInRuta === 'function'
        ? crearIconoMapaInRuta('destino')
        : undefined;

    const mOrigen = L.marker(coordsOrigen, iconoOrigen ? { icon: iconoOrigen } : undefined)
        .addTo(mapa)
        .bindPopup(crearContenidoPopup('Salida (Vehículo):', ORIGEN))
        .openPopup();

    const mDestino = L.marker(coordsDestino, iconoDestino ? { icon: iconoDestino } : undefined)
        .addTo(mapa)
        .bindPopup(crearContenidoPopup('Destino:', DESTINO));

    const linea = L.polyline([coordsOrigen, coordsDestino], {
        color: '#dc3545',
        weight: 4,
        dashArray: '8, 8'
    }).addTo(mapa);

    mapa.fitBounds(L.featureGroup([mOrigen, mDestino, linea]).getBounds(), {
        padding: [40, 40]
    });
    
    // 2. Control Ojo Patente (Revelado temporal con límite de seguridad)
    const btnVerPatente = document.getElementById('btn-toggle-patente');
    const badgePatente = document.getElementById('badge-patente');
    let revelada = false;

    if (btnVerPatente && badgePatente) {
        if (!PATENTE_REAL) {
            btnVerPatente.style.display = 'none';
        } else {
            btnVerPatente.addEventListener('click', () => {
                revelada = !revelada;
                if (revelada) {
                    badgePatente.textContent = PATENTE_REAL;
                    btnVerPatente.innerHTML = "<i class='bx bx-hide'></i> Ocultar";
                    btnVerPatente.classList.replace('btn-outline-secondary', 'btn-secondary');

                    // Se vuelve a ofuscar automáticamente tras 10 segundos por privacidad
                    setTimeout(() => {
                        badgePatente.textContent = PATENTE_OFUSCADA;
                        btnVerPatente.innerHTML = "<i class='bx bx-show'></i> Ver patente";
                        btnVerPatente.classList.replace('btn-secondary', 'btn-outline-secondary');
                        revelada = false;
                    }, 10000);
                } else {
                    badgePatente.textContent = PATENTE_OFUSCADA;
                    btnVerPatente.innerHTML = "<i class='bx bx-show'></i> Ver patente";
                    btnVerPatente.classList.replace('btn-secondary', 'btn-outline-secondary');
                }
            });
        }
    }

    // 3. Confirmar Llegada del Pasajero
    const btnConfirmarLlegada = document.getElementById('btn-confirmar-llegada');
    if (btnConfirmarLlegada) {
        btnConfirmarLlegada.addEventListener('click', async () => {
            const confirmacion = await Swal.fire({
                title: '¿Confirmar llegada?',
                text: '¿Confirmas que ya te bajaste y llegaste a tu destino conforme?',
                icon: 'question',
                showCancelButton: true,
                confirmButtonColor: '#198754',
                cancelButtonColor: '#6c757d',
                confirmButtonText: 'Sí, llegué bien',
                cancelButtonText: 'Aún no'
            });

            if (!confirmacion.isConfirmed) return;

            try {
                const response = await fetch(URL_CONFIRMAR_LLEGADA, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': CSRF_TOKEN,
                        'X-Requested-With': 'XMLHttpRequest'
                    }
                });
                const data = await response.json();

                if (data.success) {
                    await Swal.fire({
                        title: '¡Llegada Confirmada!',
                        text: 'Gracias por viajar con InRuta. ¿Te gustaría evaluar al conductor?',
                        icon: 'success',
                        confirmButtonColor: '#198754',
                        confirmButtonText: 'Evaluar Conductor'
                    });

                    // Actualizar la UI para reflejar el estado finalizado
                    const contenedorLlegada = document.getElementById('contenedor-confirmar-llegada');
                    if (contenedorLlegada) {
                        const alertaExito = document.createElement('div');
                        alertaExito.className = 'alert alert-success d-flex align-items-center mb-4 rounded-4 p-3 shadow-sm';
                        alertaExito.role = 'alert';
                        alertaExito.id = 'alerta-llegada-confirmada';
                        alertaExito.innerHTML = `
                            <i class='bx bxs-check-circle fs-3 me-2'></i>
                            <div>
                                <strong>Llegada confirmada:</strong> Has registrado tu descenso exitoso en este viaje.
                            </div>
                        `;
                        contenedorLlegada.replaceWith(alertaExito);
                    }

                    // Actualizar etapa de llegada en el stepper
                    const stepItems = document.querySelectorAll('.stepper-container .step-item');
                    if (stepItems.length >= 4) {
                        stepItems.forEach(item => item.classList.remove('active'));
                        stepItems[3].classList.add('completed', 'active');
                    }

                    // Abrir modal de evaluación rápida tipo Discord
                    const modalEl = document.getElementById('modalEvaluacion');
                    if (modalEl && window.bootstrap && typeof window.bootstrap.Modal === 'function') {
                        const modalEval = new window.bootstrap.Modal(modalEl);
                        modalEval.show();
                    }
                } else {
                    Swal.fire('Atención', data.message || 'No fue posible registrar la confirmación.', 'warning');
                }
            } catch (err) {
                Swal.fire('Error', 'Hubo un problema de conexión con el servidor.', 'error');
            }
        });
    }

    // 4. Sistema de Evaluación rápida (Discord / InRuta)
    let puntuacionSeleccionada = 5;
    const estrellas = document.querySelectorAll('.star-rating-item');

    estrellas.forEach(star => {
        star.addEventListener('click', () => {
            puntuacionSeleccionada = parseInt(star.dataset.value);
            estrellas.forEach(s => {
                const val = parseInt(s.dataset.value);
                if (val <= puntuacionSeleccionada) {
                    s.classList.replace('bx-star', 'bxs-star');
                    s.classList.add('text-warning');
                } else {
                    s.classList.replace('bxs-star', 'bx-star');
                    s.classList.remove('text-warning');
                }
            });
        });
    });

    // Etiquetas rápidas tipo Discord
    document.querySelectorAll('.badge-tag-eval').forEach(badge => {
        badge.addEventListener('click', () => {
            badge.classList.toggle('active');
        });
    });

    // Enviar Evaluación
    const btnEnviarEval = document.getElementById('btn-enviar-evaluacion');
    if (btnEnviarEval) {
        btnEnviarEval.addEventListener('click', async () => {
            await Swal.fire({
                title: '¡Evaluación Registrada!',
                text: 'Tus comentarios ayudan a mantener una comunidad segura y de confianza.',
                icon: 'success',
                confirmButtonColor: '#198754'
            });
            window.location.href = URL_HOME;
        });
    }

    // 5. Cancelar Reserva
    const btnCancelarReserva = document.getElementById('btn-cancelar-reserva');
    if (btnCancelarReserva) {
        btnCancelarReserva.addEventListener('click', async (evento) => {
            if (evento) {
                evento.preventDefault();
            }
            const urlDestino = (
                btnCancelarReserva.dataset.url
                || URL_CANCELAR_RESERVA
            );
            if (!urlDestino) {
                return;
            }

            const motivoDefecto = (
                btnCancelarReserva.dataset.motivoDefecto
                || 'Cancelación voluntaria por el pasajero'
            );

            const confirmacion = await Swal.fire({
                title: '¿Cancelar tu reserva?',
                text: 'Liberarás tu cupo en este vehículo. Si el viaje ya inició o está próximo a iniciar, podría aplicar penalización.',
                icon: 'warning',
                input: 'text',
                inputPlaceholder: 'Motivo de la cancelación (opcional)',
                showCancelButton: true,
                confirmButtonColor: '#dc3545',
                cancelButtonColor: '#6c757d',
                confirmButtonText: 'Sí, cancelar reserva',
                cancelButtonText: 'Volver'
            });

            if (!confirmacion.isConfirmed) return;

            const motivoIngresado = (
                typeof confirmacion.value === 'string'
                && confirmacion.value.trim()
            ) ? confirmacion.value.trim() : motivoDefecto;

            try {
                const formData = new FormData();
                formData.append('motivo', motivoIngresado);
                if (CSRF_TOKEN) {
                    formData.append('csrfmiddlewaretoken', CSRF_TOKEN);
                }

                const response = await fetch(urlDestino, {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': CSRF_TOKEN,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    body: formData
                });
                const data = await response.json();

                if (data.success) {
                    if (data.penalizado) {
                        await Swal.fire({
                            title: 'Penalización aplicada',
                            text: data.message || 'Tu reserva fue cancelada con penalización.',
                            icon: 'warning',
                            confirmButtonColor: '#ffc107'
                        });
                    } else {
                        await Swal.fire({
                            title: 'Reserva Cancelada',
                            text: data.message || 'Tu reserva fue cancelada exitosamente.',
                            icon: 'success',
                            confirmButtonColor: '#198754'
                        });
                    }
                    window.location.href = URL_HOME;
                } else {
                    Swal.fire('Error', data.message || 'No fue posible cancelar.', 'error');
                }
            } catch (err) {
                Swal.fire('Error', 'Hubo un problema de conexión con el servidor.', 'error');
            }
        });
    }
});