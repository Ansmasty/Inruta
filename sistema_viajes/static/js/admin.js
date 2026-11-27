document.addEventListener('DOMContentLoaded', () => {
    const mostrarAlertaAdmin = (titulo, texto, icono = 'warning') => {
        if (window.Swal && typeof window.Swal.fire === 'function') {
            window.Swal.fire({
                title: titulo,
                text: texto,
                icon: icono,
                confirmButtonColor: '#dc3545',
            });
        } else {
            window.alert(texto);
        }
    };

    // 1. Validacion cruzada de fechas (Desde <= Hasta) y bloqueo en el datepicker
    document.querySelectorAll('[data-filter-form]').forEach((form) => {
        const inputDesde = form.querySelector('#fecha_desde, [name="fecha_desde"]');
        const inputHasta = form.querySelector('#fecha_hasta, [name="fecha_hasta"]');
        const inputProposito = document.getElementById('proposito');
        if (inputProposito) {
            inputProposito.maxLength = 80;
        }

        const sincronizarLimitesFechas = () => {
            if (!inputDesde || !inputHasta) {
                return;
            }
            if (inputDesde.value) {
                inputHasta.min = inputDesde.value;
            } else {
                inputHasta.removeAttribute('min');
            }
            if (inputHasta.value) {
                inputDesde.max = inputHasta.value;
            } else {
                inputDesde.removeAttribute('max');
            }
        };

        if (inputDesde && inputHasta) {
            sincronizarLimitesFechas();
            inputDesde.addEventListener('change', () => {
                sincronizarLimitesFechas();
                if (inputDesde.value && inputHasta.value && inputDesde.value > inputHasta.value) {
                    mostrarAlertaAdmin(
                        'Rango de fechas inválido',
                        'La fecha "Desde" no puede ser posterior a la fecha "Hasta".',
                        'warning'
                    );
                    inputDesde.value = inputHasta.value;
                    sincronizarLimitesFechas();
                }
            });
            inputHasta.addEventListener('change', () => {
                sincronizarLimitesFechas();
                if (inputDesde.value && inputHasta.value && inputHasta.value < inputDesde.value) {
                    mostrarAlertaAdmin(
                        'Rango de fechas inválido',
                        'La fecha "Hasta" no puede ser anterior a la fecha "Desde".',
                        'warning'
                    );
                    inputHasta.value = inputDesde.value;
                    sincronizarLimitesFechas();
                }
            });
        }

        form.addEventListener('submit', (evento) => {
            if (
                inputDesde
                && inputHasta
                && inputDesde.value
                && inputHasta.value
                && inputDesde.value > inputHasta.value
            ) {
                evento.preventDefault();
                mostrarAlertaAdmin(
                    'Rango de fechas inválido',
                    'La fecha "Desde" no puede ser superior a la fecha "Hasta". Corrígelas antes de filtrar.',
                    'error'
                );
                return;
            }

            const submit = form.querySelector('button[type="submit"]');
            if (submit) {
                submit.disabled = true;
                submit.textContent = 'Actualizando...';
            }
        });
    });

    // 2. Exportacion de reportes CSV / PDF con validacion
    document.querySelectorAll('[data-export-format]').forEach((button) => {
        button.addEventListener('click', async () => {
            const url = button.dataset.exportUrl;
            if (!url) {
                mostrarAlertaAdmin('Ruta no disponible', 'La ruta de exportación aún no está conectada.', 'error');
                return;
            }

            const form = button.closest('form');
            const inputProposito = form ? form.querySelector('[name="proposito"]') : null;
            const proposito = inputProposito ? inputProposito.value.trim() : '';

            if (!proposito || proposito.length > 255) {
                mostrarAlertaAdmin(
                    'Propósito requerido',
                    'El propósito es obligatorio y debe tener hasta 255 caracteres.',
                    'warning'
                );
                if (inputProposito) inputProposito.focus();
                return;
            }

            const formato = (button.dataset.exportFormat || 'csv').toLowerCase();
            const params = new URLSearchParams(new FormData(form));
            params.set('proposito', proposito);
            params.set('formato', formato);

            const textoOriginal = button.innerHTML;
            button.disabled = true;
            button.textContent = 'Generando...';

            try {
                const respuesta = await fetch(`${url}?${params.toString()}`, {
                    method: 'GET',
                    headers: { 'X-Requested-With': 'XMLHttpRequest' },
                });

                if (!respuesta.ok) {
                    const mensajeError = (await respuesta.text()) || 'No fue posible generar el reporte.';
                    mostrarAlertaAdmin('No se pudo exportar', mensajeError, 'error');
                    return;
                }

                const blob = await respuesta.blob();
                const urlDescarga = window.URL.createObjectURL(blob);
                const enlace = document.createElement('a');
                enlace.href = urlDescarga;
                enlace.download = `reporte_institucional.${formato}`;
                document.body.appendChild(enlace);
                enlace.click();
                enlace.remove();
                window.URL.revokeObjectURL(urlDescarga);

                mostrarAlertaAdmin(
                    '¡Reporte exportado!',
                    `El archivo reporte_institucional.${formato} se ha descargado correctamente.`,
                    'success'
                );
            } catch {
                mostrarAlertaAdmin('Error de conexión', 'Hubo un problema al comunicarse con el servidor.', 'error');
            } finally {
                button.disabled = false;
                button.innerHTML = textoOriginal;
            }
        });
    });

    document.querySelectorAll('[data-bs-toggle="modal"]').forEach((button) => {
        button.addEventListener('click', () => {
            const modal = document.querySelector(button.dataset.bsTarget);
            if (!modal) return;
            modal.classList.add('show');
            modal.style.display = 'block';
            modal.removeAttribute('aria-hidden');
        });
    });

    document.querySelectorAll('[data-bs-dismiss="modal"]').forEach((button) => {
        button.addEventListener('click', () => {
            const modal = button.closest('.modal');
            if (!modal) return;
            modal.classList.remove('show');
            modal.style.display = 'none';
            modal.setAttribute('aria-hidden', 'true');
        });
    });
});