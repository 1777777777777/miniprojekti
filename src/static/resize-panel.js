const storageKey = 'folderPanelWidth';
const minWidth = 160;
const maxAllowedWidth = 480;
const defaultWidth = 240;

function loadSavedWidth() {
    try {
        const saved = Number(localStorage.getItem(storageKey));
        if (Number.isFinite(saved) && saved >= minWidth && saved <= maxAllowedWidth) {
            return Math.round(saved);
        }
    } catch {}
    return defaultWidth;
}

function saveWidth(width) {
    try {
        localStorage.setItem(storageKey, String(width));
    } catch {}
}

function maxViewportWidth() {
    return Math.min(maxAllowedWidth, Math.max(minWidth, window.innerWidth - 320));
}

function clampWidth(targetWidth) {
    return Math.min(maxViewportWidth(), Math.max(minWidth, Math.round(targetWidth)));
}

let preferredWidth = loadSavedWidth();
document.documentElement.style.setProperty('--folder-width', `${clampWidth(preferredWidth)}px`);

document.addEventListener('DOMContentLoaded', () => {
    const folders = document.getElementById('folders');
    const resizer = document.querySelector('.resizer');

    function applyWidth(targetWidth) {
        const maxWidth = maxViewportWidth();
        const nextWidth = Math.min(maxWidth, Math.max(minWidth, Math.round(targetWidth)));
        document.documentElement.style.setProperty('--folder-width', `${nextWidth}px`);
        resizer.setAttribute('aria-valuemax', maxWidth);
        resizer.setAttribute('aria-valuenow', nextWidth);
        return nextWidth;
    }

    function setUserWidth(width) {
        preferredWidth = applyWidth(width);
        saveWidth(preferredWidth);
    }

    resizer.addEventListener('pointerdown', (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        resizer.setPointerCapture(event.pointerId);
        resizer.classList.add('dragging');
    });

    resizer.addEventListener('pointermove', (event) => {
        if (!resizer.hasPointerCapture(event.pointerId)) return;
        setUserWidth(event.clientX - folders.getBoundingClientRect().left);
    });

    resizer.addEventListener('pointerup', (event) => {
        if (resizer.hasPointerCapture(event.pointerId)) {
            resizer.releasePointerCapture(event.pointerId);
        }
    });

    resizer.addEventListener('lostpointercapture', () => {
        resizer.classList.remove('dragging');
    });

    resizer.addEventListener('keydown', (event) => {
        const current = Number(resizer.getAttribute('aria-valuenow'));
        const widths = {
            ArrowLeft: current - 16,
            ArrowRight: current + 16,
            Home: minWidth,
            End: maxAllowedWidth,
        };
        if (!Object.hasOwn(widths, event.key)) return;
        event.preventDefault();
        setUserWidth(widths[event.key]);
    });

    function fitFolders() {
        if (resizer.offsetWidth) applyWidth(preferredWidth);
    }

    window.addEventListener('resize', fitFolders);
    fitFolders();
});
