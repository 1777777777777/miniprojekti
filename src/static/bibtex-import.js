// Header-triggered BibTeX import popover with file dropzone and clear button.

(() => {
const triggerBtn = document.getElementById('import-bibtex-trigger');
const popoverEl = document.getElementById('bibtex-import-popover');
const fileInput = document.getElementById('bibtex-file');
const dropzoneEl = document.getElementById('bibtex-dropzone');
const fileChipEl = document.getElementById('bibtex-file-chip');
const fileNameEl = document.getElementById('bibtex-file-name');
const clearBtn = document.getElementById('clear-bibtex-file');
const cancelBtn = document.getElementById('bibtex-import-cancel');
const submitBtn = document.getElementById('bibtex-import-submit');

if (!triggerBtn || !popoverEl || !fileInput) return;

function positionPopover() {
    const r = triggerBtn.getBoundingClientRect();
    const popRect = popoverEl.getBoundingClientRect();
    const left = Math.max(6, Math.min(r.right - popRect.width, window.innerWidth - popRect.width - 6));
    const top = Math.max(6, Math.min(r.bottom + 4, window.innerHeight - popRect.height - 6));
    popoverEl.style.left = `${Math.round(left)}px`;
    popoverEl.style.top = `${Math.round(top)}px`;
}

function syncFileState() {
    const file = fileInput.files?.[0] || null;
    const hasFile = Boolean(file);
    dropzoneEl.hidden = hasFile;
    fileChipEl.hidden = !hasFile;
    clearBtn.hidden = !hasFile;
    submitBtn.disabled = !hasFile;
    fileNameEl.textContent = hasFile ? file.name : '';
    fileNameEl.title = hasFile ? file.name : '';
    if (!popoverEl.hidden) positionPopover();
}

function closePopover(restoreFocus = false) {
    if (popoverEl.hidden) return;
    popoverEl.hidden = true;
    triggerBtn.setAttribute('aria-expanded', 'false');
    dropzoneEl.classList.remove('is-dragover');
    if (restoreFocus) triggerBtn.focus();
}

function openPopover() {
    window.ActionMenu?.close?.();
    popoverEl.hidden = false;
    triggerBtn.setAttribute('aria-expanded', 'true');
    syncFileState();
}

triggerBtn.addEventListener('click', () => {
    if (popoverEl.hidden) {
        openPopover();
    } else {
        closePopover();
    }
});

cancelBtn?.addEventListener('click', () => closePopover(true));

fileInput.addEventListener('change', syncFileState);

clearBtn?.addEventListener('click', () => {
    fileInput.value = '';
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
    fileInput.focus();
});

dropzoneEl.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzoneEl.classList.add('is-dragover');
});

dropzoneEl.addEventListener('dragleave', () => {
    dropzoneEl.classList.remove('is-dragover');
});

dropzoneEl.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzoneEl.classList.remove('is-dragover');
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    const transfer = new DataTransfer();
    transfer.items.add(file);
    fileInput.files = transfer.files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
});

document.addEventListener('pointerdown', (e) => {
    if (popoverEl.hidden) return;
    if (popoverEl.contains(e.target) || triggerBtn.contains(e.target)) return;
    closePopover();
});

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !popoverEl.hidden) {
        e.preventDefault();
        closePopover(true);
    }
});

window.addEventListener('resize', () => {
    if (!popoverEl.hidden) positionPopover();
});

syncFileState();
})();
