// Reference multi-selection via left edge strip, Ctrl/Cmd+Click, Shift+Click,
// double-click, Ctrl/Cmd+A, and Escape. Exposes window.ReferenceSelection.

const listEl = document.querySelector('.reference-list');

const selectedIds = new Set();
let anchorId = null;

function getReferenceItems() {
    return listEl ? [...listEl.querySelectorAll('.reference[data-ref-id]')] : [];
}

function getSelectedIds() {
    if (selectedIds.size === 0) return [];
    return getReferenceItems()
        .map((item) => Number(item.dataset.refId))
        .filter((id) => selectedIds.has(id));
}

function getTargets(row) {
    const rows = row.classList.contains('selected')
        ? [...listEl.querySelectorAll('.reference.selected')]
        : [row];
    const folderId = row.dataset.refFolderId;
    return {
        rows,
        refIds: rows.map((item) => Number(item.dataset.refId)),
        commonFolderId: rows.every((item) => item.dataset.refFolderId === folderId)
            ? Number(folderId) : null,
    };
}

function setRowSelected(row, isSelected) {
    row.classList.toggle('selected', isSelected);
    row.setAttribute('aria-selected', String(isSelected));
    const selectBtn = row.querySelector('.reference-select');
    if (selectBtn) {
        selectBtn.setAttribute('aria-checked', String(isSelected));
    }
}

function toggleReference(row, id) {
    const isSelected = !selectedIds.has(id);
    if (isSelected) {
        selectedIds.add(id);
    } else {
        selectedIds.delete(id);
    }
    anchorId = selectedIds.size > 0 ? id : null;
    window.ActionMenu?.close?.();
    setRowSelected(row, isSelected);
}

function selectRange(toId, additive) {
    const items = getReferenceItems();
    const ids = items.map((item) => Number(item.dataset.refId));
    if (ids.length === 0) return;

    const fromId = anchorId !== null && ids.includes(anchorId) ? anchorId : toId;
    const startIdx = ids.indexOf(fromId);
    const endIdx = ids.indexOf(toId);
    if (startIdx === -1 || endIdx === -1) return;

    if (!additive) {
        selectedIds.clear();
    }
    const [low, high] = startIdx <= endIdx ? [startIdx, endIdx] : [endIdx, startIdx];
    for (let i = low; i <= high; i += 1) {
        selectedIds.add(ids[i]);
    }
    anchorId = fromId;
    window.ActionMenu?.close?.();
    items.forEach((item, idx) => {
        setRowSelected(item, selectedIds.has(ids[idx]));
    });
}

function selectAll() {
    const items = getReferenceItems();
    if (items.length === 0) return;
    items.forEach((item) => {
        selectedIds.add(Number(item.dataset.refId));
        setRowSelected(item, true);
    });
    if (anchorId === null) {
        anchorId = Number(items[0].dataset.refId);
    }
    window.ActionMenu?.close?.();
}

function clearSelection() {
    if (selectedIds.size === 0) return;
    selectedIds.clear();
    anchorId = null;
    window.ActionMenu?.close?.();
    listEl?.querySelectorAll('.reference.selected').forEach((row) => {
        setRowSelected(row, false);
    });
}

if (listEl) {
    listEl.addEventListener('mousedown', (e) => {
        if (e.button !== 0) return;
        if (e.target.closest('.reference-select')) {
            e.preventDefault();
            return;
        }
        if (e.target.closest('a, button, input')) return;

        const row = e.target.closest('.reference[data-ref-id]');
        if (!row) return;

        if (e.detail === 2 && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
            if (e.target.closest('.citation-key')) return;
            e.preventDefault();
            toggleReference(row, Number(row.dataset.refId));
            return;
        }
        if (e.ctrlKey || e.metaKey || e.shiftKey) {
            e.preventDefault();
        }
    });

    listEl.addEventListener('click', (e) => {
        if (e.button !== 0) return;
        const isStrip = Boolean(e.target.closest('.reference-select'));
        if (!isStrip && e.target.closest('a, button, input')) return;

        const row = e.target.closest('.reference[data-ref-id]');
        if (!row) return;
        const id = Number(row.dataset.refId);

        if (e.shiftKey) {
            selectRange(id, e.ctrlKey || e.metaKey);
        } else if (isStrip || e.ctrlKey || e.metaKey) {
            toggleReference(row, id);
        } else {
            anchorId = id;
        }
    });

    document.addEventListener('mousedown', (e) => {
        if (e.button !== 0 || selectedIds.size === 0) return;
        if (e.target.closest('.reference[data-ref-id], #action-menu')) return;
        if (e.target === listEl) {
            const items = getReferenceItems();
            if (items.length > 0) {
                const top = items[0].getBoundingClientRect().top;
                const bottom = items[items.length - 1].getBoundingClientRect().bottom;
                if (e.clientY >= top && e.clientY <= bottom) return;
            }
        }
        clearSelection();
    });

    document.addEventListener('keydown', (e) => {
        if (e.defaultPrevented) return;
        if (e.key === 'Escape' && selectedIds.size > 0) {
            const actionMenu = document.getElementById('action-menu');
            if (!actionMenu || actionMenu.hidden) {
                clearSelection();
            }
        } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a') {
            if (e.target.closest('input, textarea, select, [contenteditable]')) return;
            if (getReferenceItems().length === 0) return;
            e.preventDefault();
            selectAll();
        }
    });
}

window.ReferenceSelection = {
    getSelectedIds,
    getTargets,
    selectAll,
    clear: clearSelection,
};
