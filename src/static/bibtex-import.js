const bibtexFileInput = document.getElementById('bibtex-file');
const clearBibtexFileButton = document.getElementById('clear-bibtex-file');

if (bibtexFileInput && clearBibtexFileButton) {
    const updateClearButton = () => {
        clearBibtexFileButton.hidden = bibtexFileInput.files.length === 0;
    };

    bibtexFileInput.addEventListener('change', updateClearButton);
    clearBibtexFileButton.addEventListener('click', () => {
        bibtexFileInput.value = '';
        bibtexFileInput.dispatchEvent(new Event('change', { bubbles: true }));
        bibtexFileInput.focus();
    });

    updateClearButton();
}
