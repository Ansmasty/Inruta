// @ts-check
/**
 * Gestion de Modo Oscuro nativo (Bootstrap 5.3 data-bs-theme) y Paletas de Colores
 * aisladas por usuario en localStorage.
 */

const PREFIJO_TEMA_USUARIO = 'inruta_tema_';
const CLAVE_ULTIMO_USUARIO = 'inruta_ultimo_usuario_activo';

/**
 * Obtiene el username activo desde los atributos data-avatar-user o sesion local.
 * @returns {string}
 */
function obtenerUsuarioTemaActual() {
    const elUsuario = /** @type {HTMLElement | null} */ (
        document.querySelector('[data-avatar-user]')
    );
    const desdeDom = (elUsuario && elUsuario.dataset.avatarUser || '').trim().toLowerCase();
    if (desdeDom) {
        try {
            localStorage.setItem(CLAVE_ULTIMO_USUARIO, desdeDom);
        } catch {
            // Ignorar si localStorage no esta disponible
        }
        return desdeDom;
    }
    try {
        return (localStorage.getItem(CLAVE_ULTIMO_USUARIO) || 'global').trim().toLowerCase();
    } catch {
        return 'global';
    }
}

/**
 * Retorna la clave de localStorage para el tema del usuario actual.
 * @returns {string}
 */
function obtenerClaveTema() {
    return `${PREFIJO_TEMA_USUARIO}${obtenerUsuarioTemaActual()}`;
}


/**
 * Inyecta las reglas CSS de las paletas y del Modo Oscuro preservando los botones
 * y cubriendo tanto vistas de usuario como el Centro de Control Administrativo.
 */
function inyectarEstilosTemas() {
    if (document.getElementById('inruta-temas-styles')) {
        return;
    }
    const style = document.createElement('style');
    style.id = 'inruta-temas-styles';
    style.textContent = `
        /* 1. Tema Oscuro (Grafito Nocturno) */
        body.tema-oscuro {
            background: linear-gradient(135deg, #0f1115 0%, #1b1f27 100%) !important;
            background-attachment: fixed !important;
            color: #e9ecef !important;
        }
        /* Contenedores, Cards y Paneles Admin */
        body.tema-oscuro .card,
        body.tema-oscuro .viaje-card,
        body.tema-oscuro .pasajero-card,
        body.tema-oscuro .historial-item,
        body.tema-oscuro .barra-acciones,
        body.tema-oscuro .modal-content,
        body.tema-oscuro .offcanvas,
        body.tema-oscuro .admin-panel,
        body.tema-oscuro .kpi-card,
        body.tema-oscuro #alertas-dropdown {
            background-color: #1e222a !important;
            color: #e9ecef !important;
            border-color: rgba(255, 255, 255, 0.12) !important;
        }
        /* Barra de navegacion del Admin */
        body.tema-oscuro .admin-nav {
            background-color: #161920 !important;
            border-bottom-color: rgba(255, 255, 255, 0.1) !important;
        }
        body.tema-oscuro .admin-nav-link {
            color: #ced4da !important;
        }
        body.tema-oscuro .admin-nav-link:hover {
            color: #ffffff !important;
            background-color: rgba(255, 255, 255, 0.05) !important;
        }
        body.tema-oscuro .admin-nav-link.active {
            color: #ff6b78 !important;
            border-bottom-color: #ff6b78 !important;
        }
        body.tema-oscuro .admin-nav-user,
        body.tema-oscuro .anonymous-ref {
            background-color: #262b36 !important;
            color: #f8f9fa !important;
            border-color: #3b4252 !important;
        }
        /* Cajas internas y cabeceras claras */
        body.tema-oscuro .viaje-card-header,
        body.tema-oscuro .viaje-meta-box,
        body.tema-oscuro .modal-header.bg-light,
        body.tema-oscuro .modal-footer.bg-light,
        body.tema-oscuro .offcanvas-header.bg-light,
        body.tema-oscuro .bg-light,
        body.tema-oscuro .badge.text-bg-light,
        body.tema-oscuro .badge.bg-light {
            background-color: #262b36 !important;
            color: #f1f3f5 !important;
            border-color: rgba(255, 255, 255, 0.12) !important;
        }
        /* Textos, titulos, labels y KPIs del Admin */
        body.tema-oscuro .text-dark,
        body.tema-oscuro .viaje-toggle-btn,
        body.tema-oscuro .card-title,
        body.tema-oscuro .form-label,
        body.tema-oscuro .admin-page-heading h2,
        body.tema-oscuro .admin-panel-title,
        body.tema-oscuro .kpi-value,
        body.tema-oscuro .dropdown-header,
        body.tema-oscuro .alerta-titulo {
            color: #f8f9fa !important;
        }
        body.tema-oscuro .text-secondary,
        body.tema-oscuro .text-muted,
        body.tema-oscuro .admin-page-heading p,
        body.tema-oscuro .kpi-label,
        body.tema-oscuro .kpi-note,
        body.tema-oscuro .alerta-mensaje,
        body.tema-oscuro .alerta-vacia,
        body.tema-oscuro .alerta-loading {
            color: #adb5bd !important;
        }
        /* Notificaciones dropdown items */
        body.tema-oscuro .alerta-item {
            background-color: #1e222a !important;
            border-bottom-color: rgba(255, 255, 255, 0.08) !important;
        }
        body.tema-oscuro .alerta-item.no-leida {
            background-color: #252b38 !important;
        }
        /* Tablas en Admin */
        body.tema-oscuro .table {
            --bs-table-bg: transparent !important;
            --bs-table-color: #e9ecef !important;
            color: #e9ecef !important;
        }
        body.tema-oscuro .table thead th,
        body.tema-oscuro .admin-table-scroll .table thead th {
            background-color: #262b36 !important;
            color: #ced4da !important;
            border-bottom-color: rgba(255, 255, 255, 0.15) !important;
        }
        body.tema-oscuro .table tbody td {
            color: #e9ecef !important;
            border-color: rgba(255, 255, 255, 0.08) !important;
        }
        body.tema-oscuro .table tbody tr:hover,
        body.tema-oscuro .table tbody tr:hover td,
        body.tema-oscuro .pasajero-card:hover,
        body.tema-oscuro .list-group-item-action:hover {
            background-color: #282e3b !important;
            color: #ffffff !important;
        }
        body.tema-oscuro .admin-table-scroll {
            border-color: rgba(255, 255, 255, 0.12) !important;
        }
        /* Listas e inputs */
        body.tema-oscuro .list-group-item {
            background-color: #1e222a !important;
            color: #e9ecef !important;
            border-color: rgba(255, 255, 255, 0.08) !important;
        }
        body.tema-oscuro .list-group-item.active {
            background-color: #dc3545 !important;
            border-color: #dc3545 !important;
            color: #ffffff !important;
        }
        body.tema-oscuro .list-group-item.text-danger {
            color: #ff6b78 !important;
        }
        body.tema-oscuro .form-control,
        body.tema-oscuro .form-select {
            background-color: #14171d !important;
            color: #f8f9fa !important;
            border-color: #3b4252 !important;
        }
        /* Preservar botones intactos en modo oscuro */
        body.tema-oscuro .btn-black,
        body.tema-oscuro.admin-shell .btn-dark {
            background-color: #111111 !important;
            color: #ffffff !important;
            border: 1px solid #495057 !important;
        }
        body.tema-oscuro .btn-outline-dark {
            color: #f8f9fa !important;
            border-color: #adb5bd !important;
        }
        body.tema-oscuro .btn-outline-dark:hover {
            background-color: #f8f9fa !important;
            color: #111111 !important;
        }

        /* 2. Tema Claro Alto Contraste */
        body.tema-claro {
            background: linear-gradient(120deg, #ffffff 0%, #e9ecef 100%) !important;
            background-attachment: fixed !important;
        }
        body.tema-claro .card,
        body.tema-claro .viaje-card,
        body.tema-claro .admin-panel,
        body.tema-claro .kpi-card {
            border: 1.5px solid #adb5bd !important;
        }

        /* 3. Tema Azul Pizarra (Descanso Visual) */
        body.tema-oceano {
            background: linear-gradient(120deg, #e6eef8 0%, #8ca6c6 100%) !important;
            background-attachment: fixed !important;
        }
    `;
    document.head.appendChild(style);
}

/**
 * Aplica el tema seleccionado al DOM y sincroniza Bootstrap data-bs-theme.
 * @param {string} tema - 'institucional' | 'oscuro' | 'claro' | 'oceano'
 */
export function aplicarTemaVisual(tema) {
    inyectarEstilosTemas();
    const temaValido = ['institucional', 'oscuro', 'claro', 'oceano'].includes(tema)
        ? tema
        : 'institucional';

    document.body.classList.remove(
        'modo-claro',
        'tema-institucional',
        'tema-oscuro',
        'tema-claro',
        'tema-oceano'
    );
    document.body.classList.add(`tema-${temaValido}`);

    if (temaValido === 'oscuro') {
        document.documentElement.setAttribute('data-bs-theme', 'dark');
    } else {
        document.documentElement.setAttribute('data-bs-theme', 'light');
    }

    const selectPaleta = /** @type {HTMLSelectElement | null} */ (
        document.getElementById('select-paleta-tema')
    );
    if (selectPaleta && selectPaleta.value !== temaValido) {
        selectPaleta.value = temaValido;
    }

    const checkboxClaro = /** @type {HTMLInputElement | null} */ (
        document.getElementById('modo-claro')
    );
    if (checkboxClaro) {
        checkboxClaro.checked = temaValido === 'oscuro';
    }
}

/**
 * Transforma el selector #destino-form en un combobox filtrable por escritura
 * que muestra un maximo de 5 opciones visibles con scroll (overflow-y: auto).
 */
export function inicializarSelectorComunasFiltrable() {
    const select = /** @type {HTMLSelectElement | null} */ (
        document.getElementById('destino-form')
    );
    if (!select || select.dataset.filtrableActivo === 'true') {
        return;
    }
    select.dataset.filtrableActivo = 'true';

    const opciones = Array.from(select.options)
        .filter((opt) => !opt.disabled && opt.value.trim() !== '')
        .map((opt) => ({
            valor: opt.value,
            texto: opt.textContent || opt.value,
        }));

    const normalizar = (/** @type {string} */ str) =>
        str.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

    // Contenedor relativo para el buscador y la lista con overflow de 5 items
    const wrapper = document.createElement('div');
    wrapper.className = 'position-relative';
    select.parentNode?.insertBefore(wrapper, select);

    const inputBusqueda = document.createElement('input');
    inputBusqueda.type = 'text';
    inputBusqueda.className = 'form-select';
    inputBusqueda.placeholder = 'Escribe o selecciona comuna destino...';
    inputBusqueda.autocomplete = 'off';
    inputBusqueda.maxLength = 25;
    if (select.value) {
        inputBusqueda.value = select.value;
    }

    // Lista desplegable con max-height de 5 opciones (~200px) y overflow-y: auto
    const lista = document.createElement('div');
    lista.className = 'list-group position-absolute w-100 shadow border';
    lista.style.cssText = (
        'max-height: 200px; overflow-y: auto; z-index: 1060; ' +
        'display: none; top: calc(100% + 4px); border-radius: 10px;'
    );

    select.style.display = 'none';
    wrapper.appendChild(inputBusqueda);
    wrapper.appendChild(lista);
    wrapper.appendChild(select);

    const renderizarOpciones = (/** @type {string} */ filtro) => {
        lista.replaceChildren();
        const termino = normalizar(filtro.trim());
        const coincidencias = opciones.filter((op) =>
            normalizar(op.texto).includes(termino)
        );

        if (coincidencias.length === 0) {
            const vacio = document.createElement('div');
            vacio.className = 'list-group-item text-secondary small py-2';
            vacio.textContent = 'No se encontraron comunas';
            lista.appendChild(vacio);
            return;
        }

        coincidencias.forEach((op) => {
            const item = document.createElement('button');
            item.type = 'button';
            item.className = (
                'list-group-item list-group-item-action py-2 text-start' +
                (select.value === op.valor ? ' active' : '')
            );
            item.textContent = op.texto;
            item.addEventListener('mousedown', (e) => {
                e.preventDefault();
                select.value = op.valor;
                inputBusqueda.value = op.texto;
                lista.style.display = 'none';
            });
            lista.appendChild(item);
        });
    };

    inputBusqueda.addEventListener('focus', () => {
        renderizarOpciones('');
        lista.style.display = 'block';
    });

    inputBusqueda.addEventListener('click', () => {
        renderizarOpciones('');
        lista.style.display = 'block';
    });

    inputBusqueda.addEventListener('input', () => {
        renderizarOpciones(inputBusqueda.value);
        lista.style.display = 'block';
    });

    inputBusqueda.addEventListener('blur', () => {
        window.setTimeout(() => {
            lista.style.display = 'none';
            // Si el texto escrito coincide con una comuna, seleccionarla
            const escrito = normalizar(inputBusqueda.value.trim());
            const exacta = opciones.find((op) => normalizar(op.texto) === escrito);
            if (exacta) {
                select.value = exacta.valor;
                inputBusqueda.value = exacta.texto;
            } else if (select.value) {
                inputBusqueda.value = select.value;
            } else {
                inputBusqueda.value = '';
            }
        }, 150);
    });
}

/**
 * Blinda el campo #cupos-form para que no permita signos (-, +, e, .)
 * ni mas de 1 digito (solo permite 1..8 en creacion, o 0..8 en modificacion).
 */
export function inicializarValidacionCupos() {
    const inputCupos = /** @type {HTMLInputElement | null} */ (
        document.getElementById('cupos-form')
    );
    if (!inputCupos) {
        return;
    }

    const permiteCero = inputCupos.getAttribute('min') === '0';
    const regexDigito = permiteCero ? /^[0-8]$/ : /^[1-8]$/;

    const teclasControl = new Set([
        'Backspace', 'Delete', 'Tab', 'Escape', 'Enter',
        'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End',
    ]);

    inputCupos.addEventListener('keydown', (e) => {
        if (teclasControl.has(e.key) || e.ctrlKey || e.metaKey) {
            return;
        }
        // Bloquear signos (-, +, e, E, ., ,), 9, 0 (si min=1) o un segundo digito
        if (!regexDigito.test(e.key)) {
            e.preventDefault();
            return;
        }
        // Si ya hay 1 digito escrito y no esta seleccionado, reemplazarlo por el nuevo
        const haySeleccion = (
            inputCupos.selectionStart !== null
            && inputCupos.selectionEnd !== null
            && inputCupos.selectionStart !== inputCupos.selectionEnd
        );
        if (inputCupos.value.length >= 1 && !haySeleccion) {
            e.preventDefault();
            inputCupos.value = e.key;
        }
    });

    inputCupos.addEventListener('input', () => {
        const patronLimpieza = permiteCero ? /[^0-8]/g : /[^1-8]/g;
        const limpio = inputCupos.value.replace(patronLimpieza, '').slice(0, 1);
        if (inputCupos.value !== limpio) {
            inputCupos.value = limpio;
        }
    });
}

/**
 * Inicializa el selector de paleta de colores y el switch de Modo Oscuro en #modal-acc.
 */
export function inicializarModoClaro() {
    inicializarSelectorComunasFiltrable();
    inicializarValidacionCupos();
    const clave = obtenerClaveTema();
    let temaGuardado = 'institucional';
    try {
        temaGuardado = localStorage.getItem(clave) || 'institucional';
    } catch {
        temaGuardado = 'institucional';
    }
    

    aplicarTemaVisual(temaGuardado);

    const checkbox = /** @type {HTMLInputElement | null} */ (
        document.getElementById('modo-claro')
    );
    if (checkbox) {
        const label = document.querySelector('label[for="modo-claro"]');
        if (label) {
            label.textContent = 'Activar Modo Oscuro (Nocturno)';
        }
        checkbox.checked = temaGuardado === 'oscuro';

        // Inyectar selector de Paleta de Colores si no existe en el modal
        const cuerpoModal = checkbox.closest('.modal-body');
        if (cuerpoModal && !document.getElementById('select-paleta-tema')) {
            const bloquePaleta = document.createElement('div');
            bloquePaleta.className = 'mb-3';
            bloquePaleta.innerHTML = `
                <label for="select-paleta-tema" class="form-label fw-semibold">
                    <i class='bx bx-palette text-danger me-1'></i>Paleta de Colores / Tema UI:
                </label>
                <select id="select-paleta-tema" class="form-select">
                    <option value="institucional">Institucional Plata (Por defecto)</option>
                    <option value="oscuro">Modo Oscuro (Grafito Nocturno)</option>
                    <option value="claro">Modo Claro (Alto Contraste)</option>
                    <option value="oceano">Azul Pizarra (Descanso Visual)</option>
                </select>
            `;
            cuerpoModal.insertBefore(bloquePaleta, checkbox.parentElement);

            const selectPaleta = /** @type {HTMLSelectElement | null} */ (
                document.getElementById('select-paleta-tema')
            );
            if (selectPaleta) {
                selectPaleta.value = temaGuardado;
                selectPaleta.addEventListener('change', () => {
                    const nuevoTema = selectPaleta.value;
                    aplicarTemaVisual(nuevoTema);
                    try {
                        localStorage.setItem(obtenerClaveTema(), nuevoTema);
                    } catch {
                        // Ignorar error de cuota
                    }
                });
            }
        }

        checkbox.addEventListener('change', function() {
            const nuevoTema = this.checked ? 'oscuro' : 'institucional';
            aplicarTemaVisual(nuevoTema);
            try {
                localStorage.setItem(obtenerClaveTema(), nuevoTema);
            } catch {
                // Ignorar error de cuota
            }
        });
    }

    const btnGuardarAcc = document.getElementById('guardar-accesibilidad');
    if (btnGuardarAcc) {
        btnGuardarAcc.addEventListener('click', function() {
            const modalAcc = document.getElementById('modal-acc');
            // @ts-ignore
            if (modalAcc && window.bootstrap && window.bootstrap.Modal) {
                // @ts-ignore
                const instancia = window.bootstrap.Modal.getInstance(modalAcc);
                if (instancia) {
                    instancia.hide();
                }
            // @ts-ignore
            } else if (window.$) {
                // @ts-ignore
                window.$('#modal-acc').modal('hide');
            }
        });
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', inicializarModoClaro);
} else {
    inicializarModoClaro();
}

