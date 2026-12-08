// Drag-and-drop moving of single or selected references onto sidebar folders.

(() => {
const refList = document.querySelector('.reference-list');
if (!refList) return;

const pillEl = document.createElement('div');
pillEl.className = 'drag-pill';
pillEl.hidden = true;
document.body.append(pillEl);

let state = null;
let suppressNextClick = false;

function getDropTarget(event, commonFolderId) {
    const row = document.elementFromPoint(event.clientX, event.clientY)
        ?.closest('#folder-list .folder-row[data-folder-id]');
    if (!row || Number(row.dataset.folderId) === commonFolderId) return null;
    return row;
}

function setDropTarget(folderRow) {
    if (state.dropTarget === folderRow) return;
    state.dropTarget?.classList.remove('drop-target');
    state.dropTarget = folderRow;
    folderRow?.classList.add('drop-target');
}

function stopDrag() {
    if (!state) return;
    const { pointerId, source, dimmedElements, dropTarget } = state;
    state = null;

    dropTarget?.classList.remove('drop-target');
    dimmedElements.forEach((el) => el.classList.remove('dragging'));
    source.classList.remove('drag-source');
    pillEl.hidden = true;

    if (source.hasPointerCapture(pointerId)) {
        source.releasePointerCapture(pointerId);
    }
}

function isTextSelectionArea(row, event) {
    if (event.target.closest('.reference-type, .reference-select')) return false;
    if (event.target.closest('h2 span, dt, dd')) return !row.classList.contains('selected');

    // Leave room to start selecting just beside a word or between lines.
    const gap = 6;
    const rightGap = 2;
    return [...row.querySelectorAll('.reference-header > *, dt, dd')].some((text) => {
        const { left, right, top, bottom } = text.getBoundingClientRect();
        return event.clientX >= left - gap && event.clientX <= right + rightGap
            && event.clientY >= top - gap && event.clientY <= bottom + gap;
    });
}

refList.addEventListener('pointerdown', (e) => {
    if (state) return;
    if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.detail > 1) return;
    if (e.target.closest('a, .more-button, input, .citation-key')) return;

    const row = e.target.closest('.reference[data-ref-id]');
    if (!row || isTextSelectionArea(row, e)) return;

    const { rows, refIds, commonFolderId } = window.ReferenceSelection.getTargets(row);
    const key = row.querySelector('.more-button')?.dataset.confirmTarget || '1 reference';

    state = {
        pointerId: e.pointerId,
        source: e.target,
        startX: e.clientX,
        startY: e.clientY,
        dragging: false,
        refIds,
        commonFolderId,
        dimmedElements: rows.length === refList.childElementCount ? [refList] : rows,
        label: refIds.length > 1 ? `${refIds.length} references` : key,
        dropTarget: null,
    };
});

window.addEventListener('pointermove', (e) => {
    if (!state || e.pointerId !== state.pointerId) return;

    if (!state.dragging && Math.hypot(e.clientX - state.startX, e.clientY - state.startY) < 5) return;
    // Read the folder under the pointer before changing styles that affect layout.
    const dropTarget = getDropTarget(e, state.commonFolderId);
    if (!state.dragging) {
        state.dragging = true;
        try { state.source.setPointerCapture(e.pointerId); } catch {}
        window.ActionMenu?.close?.();
        window.getSelection()?.removeAllRanges();
        state.source.classList.add('drag-source');
        state.dimmedElements.forEach((el) => el.classList.add('dragging'));
        pillEl.textContent = state.label;
        pillEl.hidden = false;
    }

    pillEl.style.transform = `translate(${e.clientX + 6}px, ${e.clientY + 6}px)`;

    setDropTarget(dropTarget);
});

window.addEventListener('pointerup', async (e) => {
    if (!state || e.pointerId !== state.pointerId) return;
    const { dragging, refIds, commonFolderId } = state;
    const dropTarget = dragging ? getDropTarget(e, commonFolderId) : null;
    stopDrag();
    if (!dragging) return;

    suppressNextClick = true;
    setTimeout(() => { suppressNextClick = false; }, 0);
    if (!dropTarget) return;

    try {
        const res = await fetch('/references/move', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                reference_ids: refIds,
                target_folder_id: Number(dropTarget.dataset.folderId),
            }),
        });
        if (res.ok) {
            window.location.reload();
        }
    } catch {
        // Leave current view intact on network error.
    }
});

function cancelPointerDrag(e) {
    if (e.pointerId === state?.pointerId) stopDrag();
}

window.addEventListener('pointercancel', cancelPointerDrag);
refList.addEventListener('lostpointercapture', cancelPointerDrag);

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && state?.dragging) {
        e.preventDefault();
        stopDrag();
    }
});

document.addEventListener('click', (e) => {
    if (!suppressNextClick) return;
    suppressNextClick = false;
    e.stopPropagation();
    e.preventDefault();
}, true);
})();
