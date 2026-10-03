document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-filter-form]').forEach((form) => {
        form.addEventListener('submit', () => {
            const submit = form.querySelector('button[type="submit"]');
            if (submit) {
                submit.disabled = true;
                submit.textContent = 'Actualizando...';
            }
        });
    });

    document.querySelectorAll('[data-export-format]').forEach((button) => {
        button.addEventListener('click', () => {
            const url = button.dataset.exportUrl;
            if (!url) {
                window.alert('La ruta de exportacion aun no esta conectada.');
                return;
            }
            const form = button.closest('form');
            const params = new URLSearchParams(new FormData(form));
            params.set('formato', button.dataset.exportFormat);
            window.location.assign(`${url}?${params.toString()}`);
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
